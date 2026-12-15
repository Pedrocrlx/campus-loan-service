"""Verify timestamp rules across daylight saving changes."""

from dataclasses import replace
from datetime import UTC, datetime, timedelta
from uuid import uuid4
from zoneinfo import ZoneInfo

import pytest
from src.domain.loan import Loan, LoanStatus
from src.domain.waitlist_subscription import WaitlistStatus, WaitlistSubscription
from src.errors import InvalidLoanError


@pytest.mark.parametrize(
    "status", [LoanStatus.reserved, LoanStatus.collected, LoanStatus.returned]
)
def test_due_date_is_48_hours_after_reservation_across_dst(status: LoanStatus) -> None:
    """Accept 48 elapsed hours and reject a 47-hour local-calendar interval."""
    reserved_at = datetime(2026, 3, 28, 12, tzinfo=ZoneInfo("Europe/Lisbon"))
    due_at = datetime(2026, 3, 30, 12, tzinfo=UTC)
    collected_at = reserved_at + timedelta(hours=1)
    loan = Loan(
        id=uuid4(),
        student_id="student",
        device_unit_id=uuid4(),
        status=status,
        reserved_at=reserved_at,
        collected_at=None if status == LoanStatus.reserved else collected_at,
        due_at=due_at,
        returned_at=due_at if status == LoanStatus.returned else None,
    )
    assert loan.due_at == due_at

    with pytest.raises(InvalidLoanError, match="Loan period must be two days"):
        replace(loan, due_at=reserved_at + timedelta(days=2))

    with pytest.raises(InvalidLoanError, match="Loan period must be two days"):
        replace(loan, due_at=None)  # type: ignore[arg-type]


def test_collection_cannot_precede_reservation_in_a_repeated_hour() -> None:
    """Reject a collection that precedes the reservation in elapsed time."""
    lisbon = ZoneInfo("Europe/Lisbon")
    with pytest.raises(InvalidLoanError, match="Collection date cannot precede"):
        Loan(
            id=uuid4(),
            student_id="student",
            device_unit_id=uuid4(),
            status=LoanStatus.collected,
            reserved_at=datetime(2026, 10, 25, 1, 30, tzinfo=lisbon, fold=1),
            collected_at=datetime(2026, 10, 25, 1, 45, tzinfo=lisbon),
            due_at=datetime(2026, 10, 27, 1, 30, tzinfo=UTC),
            returned_at=None,
        )


def test_notification_cannot_precede_subscription_in_a_repeated_hour() -> None:
    """Reject a notification that precedes the subscription in elapsed time."""
    lisbon = ZoneInfo("Europe/Lisbon")
    with pytest.raises(ValueError, match="Notified date cannot be before subscription"):
        WaitlistSubscription(
            id=uuid4(),
            student_id="student",
            device_model_id=uuid4(),
            status=WaitlistStatus.notified,
            created_at=datetime(2026, 10, 25, 1, 30, tzinfo=lisbon, fold=1),
            notified_at=datetime(2026, 10, 25, 1, 45, tzinfo=lisbon),
        )
