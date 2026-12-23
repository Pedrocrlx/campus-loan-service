"""Subscribe students to the waitlist in PostgreSQL."""

from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager
from datetime import UTC, datetime
from uuid import UUID, uuid4

from psycopg.errors import ForeignKeyViolation, UniqueViolation
from sqlalchemy import exists, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession
from src.adapters.postgresql.device_unit_repository import (
    PostgreSQLDeviceUnitRepository,
)
from src.adapters.postgresql.models import (
    ACTIVE_LOAN_STATUSES,
    LoanRow,
    WaitlistSubscriptionRow,
)
from src.domain.waitlist_subscription import WaitlistStatus, WaitlistSubscription
from src.errors import PendingWaitlistSubscriptionError, UnknownStudentError


class PostgreSQLWaitlistRepository:
    """Create subscriptions in PostgreSQL."""

    def __init__(self, session: AsyncSession) -> None:
        """Initialize the repository with a database session.

        Args:
            session: Session used for inventory and subscription operations.
        """
        self.session = session

    @asynccontextmanager
    async def transaction(
        self, device_model_id: UUID
    ) -> AsyncGenerator[PostgreSQLDeviceUnitRepository]:
        """Lock active loans and provide inventory access in the same transaction.

        Args:
            device_model_id: Identifier of the Catalog device model.

        Yields:
            An inventory repository bound to the transaction's database session.
        """
        async with self.session.begin():
            # Keep active loans stable while checking availability and subscribing.
            await self.session.execute(
                select(LoanRow.id)
                .where(
                    LoanRow.device_model_id == device_model_id,
                    LoanRow.status.in_(ACTIVE_LOAN_STATUSES),
                )
                .with_for_update(read=True)
            )
            yield PostgreSQLDeviceUnitRepository(self.session)

    async def has_pending_subscription(
        self, student_id: str, device_model_id: UUID
    ) -> bool:
        """Check whether a student has a pending subscription for a model.

        Args:
            student_id: Identifier of the student.
            device_model_id: Identifier of the Catalog device model.

        Returns:
            True if a pending subscription exists, otherwise False.
        """
        return bool(
            await self.session.scalar(
                select(
                    exists().where(
                        WaitlistSubscriptionRow.student_id == student_id,
                        WaitlistSubscriptionRow.device_model_id == device_model_id,
                        WaitlistSubscriptionRow.status == WaitlistStatus.pending,
                    )
                )
            )
        )

    async def subscribe(
        self, student_id: str, device_model_id: UUID
    ) -> WaitlistSubscription:
        """Persist a pending waitlist subscription.

        Args:
            student_id: Identifier of the student joining the waitlist.
            device_model_id: Identifier of the Catalog device model.

        Returns:
            The persisted pending waitlist subscription.

        Raises:
            PendingWaitlistSubscriptionError: If a pending subscription already exists.
            UnknownStudentError: If the student does not exist.
        """
        subscription = WaitlistSubscription(
            id=uuid4(),
            student_id=student_id,
            device_model_id=device_model_id,
            status=WaitlistStatus.pending,
            created_at=datetime.now(UTC),
        )
        self.session.add(
            WaitlistSubscriptionRow(
                id=subscription.id,
                student_id=subscription.student_id,
                device_model_id=subscription.device_model_id,
                status=subscription.status,
                created_at=subscription.created_at,
            )
        )
        try:
            # Flush here to translate a duplicate detected by the unique index.
            await self.session.flush()
        except IntegrityError as error:
            if (
                isinstance(error.orig, UniqueViolation)
                and error.orig.diag.constraint_name
                == "uq_waitlist_pending_student_model"
            ):
                raise PendingWaitlistSubscriptionError from error
            if (
                isinstance(error.orig, ForeignKeyViolation)
                and error.orig.diag.constraint_name
                == "waitlist_subscriptions_student_id_fkey"
            ):
                raise UnknownStudentError from error
            raise
        return subscription
