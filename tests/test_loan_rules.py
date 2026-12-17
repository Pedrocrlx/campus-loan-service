"""Check which dates a loan can have."""

from datetime import UTC, datetime, timedelta
from uuid import uuid4

import pytest
from src.domain.loan import Loan, LoanStatus
from src.errors import InvalidLoanError

RESERVED_AT = datetime(2026, 1, 1, 10, tzinfo=UTC)
DUE_AT = datetime(2026, 1, 3, 10, tzinfo=UTC)
ONE_SECOND = timedelta(seconds=1)


def create_loan(
    status=LoanStatus.reserved,
    student_id="student",
    due_at=DUE_AT,
    collected_at=None,
    returned_at=None,
):
    return Loan(
        id=uuid4(),
        student_id=student_id,
        device_unit_id=uuid4(),
        status=status,
        reserved_at=RESERVED_AT,
        due_at=due_at,
        collected_at=collected_at,
        returned_at=returned_at,
    )


def test_loan_is_due_48_hours_after_reservation():
    loan = create_loan()

    assert loan.due_at == loan.reserved_at + timedelta(hours=48)


@pytest.mark.parametrize("due_at", [None, DUE_AT - ONE_SECOND, DUE_AT + ONE_SECOND])
def test_loan_rejects_missing_or_incorrect_deadline(due_at):
    with pytest.raises(InvalidLoanError):
        create_loan(due_at=due_at)


@pytest.mark.parametrize("student_id", ["", "  "])
def test_loan_requires_a_student_id(student_id):
    with pytest.raises(InvalidLoanError):
        create_loan(student_id=student_id)


def test_reserved_loan_has_no_collection_or_return_date():
    loan = create_loan()

    assert loan.collected_at is None
    assert loan.returned_at is None


def test_student_can_collect_at_reservation_time():
    loan = create_loan(LoanStatus.collected, collected_at=RESERVED_AT)

    assert loan.collected_at == RESERVED_AT
    assert loan.returned_at is None


def test_student_can_return_at_collection_time():
    loan = create_loan(
        LoanStatus.returned, collected_at=RESERVED_AT, returned_at=RESERVED_AT
    )

    assert loan.returned_at == loan.collected_at


@pytest.mark.parametrize(
    ("status", "collected_at", "returned_at"),
    [
        (LoanStatus.reserved, RESERVED_AT, None),
        (LoanStatus.reserved, None, RESERVED_AT),
        (LoanStatus.reserved, RESERVED_AT, RESERVED_AT),
        (LoanStatus.collected, None, None),
        (LoanStatus.collected, None, RESERVED_AT),
        (LoanStatus.collected, RESERVED_AT, RESERVED_AT),
        (LoanStatus.returned, None, None),
        (LoanStatus.returned, RESERVED_AT, None),
        (LoanStatus.returned, None, RESERVED_AT),
    ],
)
def test_loan_rejects_dates_that_do_not_match_its_status(
    status, collected_at, returned_at
):
    with pytest.raises(InvalidLoanError):
        create_loan(status, collected_at=collected_at, returned_at=returned_at)


def test_student_cannot_collect_before_reserving():
    with pytest.raises(InvalidLoanError):
        create_loan(LoanStatus.collected, collected_at=RESERVED_AT - ONE_SECOND)


def test_student_cannot_return_before_collecting():
    with pytest.raises(InvalidLoanError):
        create_loan(
            LoanStatus.returned,
            collected_at=RESERVED_AT + ONE_SECOND,
            returned_at=RESERVED_AT,
        )


def test_late_return_keeps_original_deadline():
    loan = create_loan(
        LoanStatus.returned, collected_at=RESERVED_AT, returned_at=DUE_AT + ONE_SECOND
    )

    assert loan.due_at == DUE_AT
