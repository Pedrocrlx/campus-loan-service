"""Define the outbound port for persisting loan reservations."""

from typing import Protocol
from uuid import UUID

from src.domain.loan import Loan


class LoanRepository(Protocol):
    """Provide persistence operations required by loan use cases."""

    async def reserve_available_unit(
        self, student_id: str, device_model_id: UUID
    ) -> Loan:
        """Allocate an eligible unit and persist its reservation atomically.

        Concurrent requests for the last available unit can create at most one
        reservation. If no eligible unit remains, no reservation is created.

        Args:
            student_id: Identifier of the student requesting the reservation.
            device_model_id: Identifier of the catalog device model.

        Returns:
            The persisted loan in reserved status for the assigned unit.

        Raises:
            ActiveStudentModelLoanError: If the student already has an active
                loan for the requested model.
        """
        ...
