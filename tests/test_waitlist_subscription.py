"""Check when a waitlist notification can be sent."""

from datetime import UTC, datetime, timedelta
from uuid import uuid4

import pytest
from src.domain.waitlist_subscription import WaitlistStatus, WaitlistSubscription

SIGNED_UP = datetime(2026, 1, 1, tzinfo=UTC)
BEFORE = SIGNED_UP - timedelta(seconds=1)
AFTER = SIGNED_UP + timedelta(seconds=1)


def create_subscription(status, notified_at=None):
    return WaitlistSubscription(
        id=uuid4(),
        student_id="student",
        device_model_id=uuid4(),
        status=status,
        created_at=SIGNED_UP,
        notified_at=notified_at,
    )


def test_pending_subscription_has_no_notification_date():
    subscription = create_subscription(WaitlistStatus.pending)
    assert subscription.notified_at is None


@pytest.mark.parametrize("notified_at", [BEFORE, SIGNED_UP, AFTER])
def test_pending_subscription_rejects_a_notification_date(notified_at):
    with pytest.raises(ValueError):
        create_subscription(WaitlistStatus.pending, notified_at)


@pytest.mark.parametrize("notified_at", [SIGNED_UP, AFTER])
def test_notification_can_be_sent_at_or_after_signup(notified_at):
    subscription = create_subscription(WaitlistStatus.notified, notified_at)
    assert subscription.notified_at == notified_at


def test_sent_notification_requires_a_date():
    with pytest.raises(ValueError):
        create_subscription(WaitlistStatus.notified)


def test_notification_cannot_be_sent_before_signup():
    with pytest.raises(ValueError):
        create_subscription(WaitlistStatus.notified, BEFORE)
