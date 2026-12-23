"""Verify waitlist subscription eligibility and persistence."""

import logging
from datetime import UTC, datetime
from unittest.mock import AsyncMock, Mock
from uuid import uuid4

import pytest
from psycopg.errors import UniqueViolation
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession
from src.adapters.postgresql.waitlist_repository import PostgreSQLWaitlistRepository
from src.application.ports.device_unit_repository import (
    DeviceModelAvailability,
    DeviceUnitRepository,
)
from src.application.ports.wait_subscription_repository import (
    WaitlistSubscriptionRepository,
)
from src.application.use_cases.subscribe_to_waitlist import SubscribeToWaitlist
from src.domain.waitlist_subscription import WaitlistStatus, WaitlistSubscription
from src.errors import (
    DeviceModelAvailableError,
    DeviceModelNotFoundError,
    PendingWaitlistSubscriptionError,
)

pytestmark = pytest.mark.anyio


@pytest.fixture
def waitlist_repository(device_repository: AsyncMock) -> AsyncMock:
    """Provide a waitlist repository whose transaction yields inventory.

    Args:
        device_repository: The mocked inventory repository.

    Returns:
        The mocked waitlist repository.
    """
    repository = AsyncMock(spec=WaitlistSubscriptionRepository)
    repository.has_pending_subscription.return_value = False
    repository.transaction.return_value.__aenter__.return_value = device_repository
    return repository


@pytest.fixture
def device_repository() -> AsyncMock:
    """Provide an inventory repository for eligibility checks.

    Returns:
        The mocked device repository.
    """
    repository = AsyncMock(spec=DeviceUnitRepository)
    repository.list_availability_by_model.return_value = []
    return repository


@pytest.fixture
def subscription(device_repository: AsyncMock) -> WaitlistSubscription:
    """Provide a pending subscription and configure its model as unavailable.

    Args:
        device_repository: The mocked inventory repository.

    Returns:
        A pending subscription for the unavailable model.
    """
    model_id = uuid4()
    device_repository.list_availability_by_model.return_value = [
        DeviceModelAvailability(uuid4(), available_count=2),
        DeviceModelAvailability(model_id, available_count=0),
    ]
    return WaitlistSubscription(
        id=uuid4(),
        student_id="student-private-id",
        device_model_id=model_id,
        status=WaitlistStatus.pending,
        created_at=datetime(2026, 1, 1, tzinfo=UTC),
    )


async def test_subscribe_rejects_model_missing_from_inventory(
    waitlist_repository: AsyncMock, device_repository: AsyncMock
) -> None:
    """Reject subscriptions for models absent from inventory."""
    device_repository.list_availability_by_model.return_value = [
        DeviceModelAvailability(uuid4(), available_count=0)
    ]

    with pytest.raises(DeviceModelNotFoundError):
        await SubscribeToWaitlist(waitlist_repository).execute("student", uuid4())

    waitlist_repository.subscribe.assert_not_awaited()


async def test_subscribe_rejects_model_with_available_units(
    waitlist_repository: AsyncMock, device_repository: AsyncMock
) -> None:
    """Reject subscriptions when the model has an available unit."""
    model_id = uuid4()
    device_repository.list_availability_by_model.return_value = [
        DeviceModelAvailability(model_id, available_count=1)
    ]

    with pytest.raises(DeviceModelAvailableError):
        await SubscribeToWaitlist(waitlist_repository).execute("student", model_id)

    waitlist_repository.subscribe.assert_not_awaited()


async def test_subscribe_rejects_existing_pending_subscription(
    waitlist_repository: AsyncMock, device_repository: AsyncMock
) -> None:
    """Reject a second pending subscription for the same student and model."""
    model_id = uuid4()
    device_repository.list_availability_by_model.return_value = [
        DeviceModelAvailability(model_id, available_count=0)
    ]
    waitlist_repository.has_pending_subscription.return_value = True

    with pytest.raises(PendingWaitlistSubscriptionError):
        await SubscribeToWaitlist(waitlist_repository).execute("student", model_id)

    waitlist_repository.has_pending_subscription.assert_awaited_once_with(
        "student", model_id
    )
    waitlist_repository.subscribe.assert_not_awaited()


async def test_subscribe_creates_pending_subscription(
    waitlist_repository: AsyncMock,
    subscription: WaitlistSubscription,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """Create a pending subscription for an eligible student and model.

    Args:
        waitlist_repository: The mocked waitlist repository.
        subscription: The pending subscription returned by the repository.
        caplog: Fixture for inspecting log records.
    """
    model_id = subscription.device_model_id
    student_id = subscription.student_id
    waitlist_repository.subscribe.return_value = subscription

    with caplog.at_level(logging.DEBUG, logger=SubscribeToWaitlist.__module__):
        result = await SubscribeToWaitlist(waitlist_repository).execute(
            student_id, model_id
        )

    assert result == subscription
    waitlist_repository.transaction.assert_called_once_with(model_id)
    waitlist_repository.has_pending_subscription.assert_awaited_once_with(
        student_id, model_id
    )
    waitlist_repository.subscribe.assert_awaited_once_with(student_id, model_id)
    assert caplog.record_tuples == [
        (
            SubscribeToWaitlist.__module__,
            logging.DEBUG,
            f"Attempting waitlist subscription | device_model_id={model_id}",
        ),
        (
            SubscribeToWaitlist.__module__,
            logging.INFO,
            f"Waitlist subscription created | subscription_id={subscription.id} | "
            f"device_model_id={model_id}",
        ),
    ]


async def test_subscribe_does_not_log_success_when_commit_fails(
    waitlist_repository: AsyncMock,
    subscription: WaitlistSubscription,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """Avoid logging a successful subscription when the transaction fails to commit.

    Args:
        waitlist_repository: The mocked waitlist repository.
        subscription: The pending subscription written before the commit fails.
        caplog: Fixture for inspecting log records.
    """
    error = TimeoutError()
    waitlist_repository.subscribe.return_value = subscription
    waitlist_repository.transaction.return_value.__aexit__.side_effect = error

    with caplog.at_level(logging.DEBUG, logger=SubscribeToWaitlist.__module__):
        with pytest.raises(TimeoutError) as caught:
            await SubscribeToWaitlist(waitlist_repository).execute(
                subscription.student_id, subscription.device_model_id
            )

    assert caught.value is error
    assert caplog.record_tuples == [
        (
            SubscribeToWaitlist.__module__,
            logging.DEBUG,
            "Attempting waitlist subscription | "
            f"device_model_id={subscription.device_model_id}",
        ),
    ]


async def test_subscribe_translates_pending_subscription_unique_violation() -> None:
    """Translate a concurrent duplicate pending subscription into a domain error."""
    cause = Mock(spec=UniqueViolation)
    cause.diag.constraint_name = "uq_waitlist_pending_student_model"
    error = IntegrityError(None, None, cause)
    session = AsyncMock(spec=AsyncSession)
    session.flush.side_effect = error

    with pytest.raises(PendingWaitlistSubscriptionError) as caught:
        await PostgreSQLWaitlistRepository(session).subscribe("student", uuid4())

    assert caught.value.__cause__ is error
