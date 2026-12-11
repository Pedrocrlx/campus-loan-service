"""Represent device loans and their lifecycle stages."""

from dataclasses import dataclass
from datetime import datetime, timedelta
from enum import Enum
from uuid import UUID

from src.domain.timestamps import as_utc
from src.errors import InvalidLoanError


class LoanStatus(Enum):
    """Describe the reservation status, collection, and return stages of a loan."""

    reserved = "reserved"
    collected = "collected"
    returned = "returned"


@dataclass(frozen=True)
class Loan:
    """Record a student's loan of a specific physical device unit.

    Attributes:
        id: Unique identifier of the loan.
        student_id: Identifier of the student who reserved the unit.
        device_unit_id: Identifier of the physical unit assigned to the loan.
        status: Current stage of the loan.
        reserved_at: Time when the unit was reserved.
        due_at: Deadline for returning the unit.
        collected_at: Time when the student collected the unit.
        returned_at: Time when the student returned the unit.
    """

    id: UUID
    student_id: str
    device_unit_id: UUID
    status: LoanStatus
    reserved_at: datetime
    due_at: datetime | None
    collected_at: datetime | None
    returned_at: datetime | None

    def __post_init__(self) -> None:
        """Validate the loan's status, required dates, and chronology.

        A reserved loan has no collection, due, or return date. A collected
        loan requires collection and due dates. A returned loan also requires
        a return date. The due date is 48 elapsed hours after collection.

        Raises:
            InvalidLoanError: If the student ID is blank, the reservation date
                is missing, the status is invalid, the dates are inconsistent
                with the status or chronology, or the loan period is incorrect.
        """

        if not self.student_id.strip():
            raise InvalidLoanError("Students ID cannot be empty")

        if not self.reserved_at:
            raise InvalidLoanError("Reserved date cannot be empty")

        if not isinstance(self.status, LoanStatus):
            raise InvalidLoanError("Invalid loan status")

        if self.collected_at is not None:
            collected_at = as_utc(self.collected_at)
            if self.returned_at is not None and as_utc(self.returned_at) < collected_at:
                raise InvalidLoanError("Return date cannot precede collection date")

            if collected_at < as_utc(self.reserved_at):
                raise InvalidLoanError(
                    "Collection date cannot precede reservation date"
                )

            due_at = as_utc(self.due_at) if self.due_at is not None else None
            if due_at != collected_at + timedelta(hours=48):
                raise InvalidLoanError("Loan period must be two days")

        if self.status == LoanStatus.reserved:
            if (
                self.collected_at is not None
                or self.due_at is not None
                or self.returned_at is not None
            ):
                raise InvalidLoanError("Invalid dates for a reserved loan")

        if self.status == LoanStatus.collected:
            if (
                self.due_at is None
                or self.collected_at is None
                or self.returned_at is not None
            ):
                raise InvalidLoanError("Invalid dates for a collected loan")

        if self.status == LoanStatus.returned:
            if (
                self.collected_at is None
                or self.due_at is None
                or self.returned_at is None
            ):
                raise InvalidLoanError("Invalid dates for a returned loan")
