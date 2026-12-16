"""Provide the use case for reserving a device unit."""

import logging
from uuid import UUID

from src.application.ports.loan_repository import (
    LoanRepository,
)
from src.domain.loan import Loan

logger = logging.getLogger(__name__)


class ReserveDevice:
    """Reserve a unit of a requested device model for a student."""

    def __init__(self, repository: LoanRepository) -> None:
        """Initialize the use case with a loan repository.

        Args:
            repository: Repository that allocates units and persists reservations.
        """
        self.repository: LoanRepository = repository

    async def execute(self, student_id: str, device_model_id: UUID) -> Loan:
        """Reserve an available unit of the requested model for the student.

        Args:
            student_id: Identifier of the student requesting the reservation.
            device_model_id: Identifier of the catalog device model.

        Returns:
            The persisted loan for the assigned unit.
        """
        logger.debug(
            "Attempting reservation | device_model_id=%s",
            device_model_id,
        )
        loan = await self.repository.reserve_available_unit(student_id, device_model_id)
        logger.info(
            "Reservation created | loan_id=%s | device_model_id=%s | device_unit_id=%s",
            loan.id,
            device_model_id,
            loan.device_unit_id,
        )
        return loan
