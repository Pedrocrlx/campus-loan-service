"""Store loan reservations in PostgreSQL."""

from datetime import UTC, datetime, timedelta
from uuid import UUID, uuid4

import sqlalchemy as sa
from psycopg.errors import UniqueViolation
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession
from src.adapters.postgresql.device_unit_repository import (
    PostgreSQLDeviceUnitRepository,
)
from src.adapters.postgresql.models import DeviceUnitRow, LoanRow
from src.domain.loan import Loan, LoanStatus
from src.errors import DeviceUnavailableError


class PostgreSQLLoanRepository:
    """Create loan reservations in PostgreSQL."""

    def __init__(self, session: AsyncSession) -> None:
        """Initialize the repository with a database session.

        Args:
            session: Session used to run database operations.
        """
        self.session = session

    async def reserve_available_unit(
        self, student_id: str, device_model_id: UUID
    ) -> Loan:
        """Reserve an available unit for an existing student.

        The student must already exist in the database.

        Args:
            student_id: Identifier of the existing student.
            device_model_id: Identifier of the requested device model.

        Returns:
            The reservation after the transaction commits.

        Raises:
            DeviceUnavailableError: If no unlocked available unit is found
                or another reservation takes the selected unit.
        """
        try:
            async with self.session.begin():
                # Find an available unit and lock it for this transaction.
                query = (
                    sa.select(DeviceUnitRow.id)
                    .where(
                        DeviceUnitRow.device_model_id == device_model_id,
                        ~PostgreSQLDeviceUnitRepository._active_loan_exists(),
                    )
                    .limit(1)
                    # Skip units locked by other transactions instead of waiting.
                    .with_for_update(skip_locked=True)
                )

                device_unit_id = (
                    await self.session.execute(query)
                ).scalar_one_or_none()

                if device_unit_id is None:
                    raise DeviceUnavailableError(
                        f"No available units for device model {device_model_id}"
                    )
                reserved_at = datetime.now(UTC)
                due_at = reserved_at + timedelta(hours=48)

                # Create the domain loan so its rules validate the reservation.
                loan = Loan(
                    id=uuid4(),
                    student_id=student_id,
                    device_unit_id=device_unit_id,
                    status=LoanStatus.reserved,
                    reserved_at=reserved_at,
                    due_at=due_at,
                    collected_at=None,
                    returned_at=None,
                )

                # Add the reservation to the session for persistence.
                self.session.add(
                    LoanRow(
                        id=loan.id,
                        student_id=loan.student_id,
                        device_unit_id=loan.device_unit_id,
                        status=loan.status,
                        reserved_at=loan.reserved_at,
                        due_at=loan.due_at,
                        collected_at=loan.collected_at,
                        returned_at=loan.returned_at,
                    )
                )

        except IntegrityError as error:
            if (
                isinstance(error.orig, UniqueViolation)
                and error.orig.diag.constraint_name == "uq_loans_active_unit"
            ):
                raise DeviceUnavailableError(
                    f"No available units for device model {device_model_id}"
                ) from error
            raise
        # The transaction commits when the block exits successfully.
        return loan
