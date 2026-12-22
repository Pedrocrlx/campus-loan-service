"""Store loan reservations in PostgreSQL."""

from datetime import UTC, datetime, timedelta
from uuid import UUID, uuid4

import sqlalchemy as sa
from psycopg.errors import ForeignKeyViolation, UniqueViolation
from sqlalchemy.exc import IntegrityError, InterfaceError, OperationalError
from sqlalchemy.exc import TimeoutError as PoolTimeout
from sqlalchemy.ext.asyncio import AsyncSession
from src.adapters.postgresql.device_unit_repository import (
    PostgreSQLDeviceUnitRepository,
)
from src.adapters.postgresql.models import DeviceUnitRow, LoanRow
from src.domain.loan import Loan, LoanStatus
from src.errors import (
    ActiveStudentModelLoanError,
    DeviceUnavailableError,
    ReservationUnavailableError,
    UnknownStudentError,
)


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
            ActiveStudentModelLoanError: If the student already has an active
                loan for the requested model.
            DeviceUnavailableError: If no unlocked available unit is found
                or another reservation takes the selected unit.
            UnknownStudentError: If the student does not exist.
            ReservationUnavailableError: If the reservation cannot be completed safely.
        """
        try:
            async with self.session.begin():
                device_unit_id = await self._lock_available_unit(device_model_id)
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
                        device_model_id=device_model_id,
                        status=loan.status,
                        reserved_at=loan.reserved_at,
                        due_at=loan.due_at,
                        collected_at=loan.collected_at,
                        returned_at=loan.returned_at,
                    )
                )

        except IntegrityError as error:
            if (
                isinstance(error.orig, ForeignKeyViolation)
                and error.orig.diag.constraint_name == "loans_student_id_fkey"
            ):
                raise UnknownStudentError from error
            if isinstance(error.orig, UniqueViolation):
                constraint = error.orig.diag.constraint_name
                if constraint == "uq_active_loan_student_model":
                    raise ActiveStudentModelLoanError from error
                if constraint == "uq_loans_active_unit":
                    raise DeviceUnavailableError(
                        f"No available units for device model {device_model_id}"
                    ) from error
            raise
        except (OperationalError, InterfaceError, PoolTimeout, TimeoutError) as error:
            raise ReservationUnavailableError from error
        # The transaction commits when the block exits successfully.
        return loan

    async def _lock_available_unit(self, device_model_id: UUID) -> UUID:
        """Lock and return an eligible unit for the requested model.

        Args:
            device_model_id: Identifier of the requested device model.

        Returns:
            The unit identifier after availability is rechecked under lock.

        Raises:
            DeviceUnavailableError: If no unlocked eligible unit remains.
        """
        available = sa.select(DeviceUnitRow.id).where(
            DeviceUnitRow.device_model_id == device_model_id,
            ~PostgreSQLDeviceUnitRepository._active_loan_exists(),
        )
        while True:
            query = available.limit(1).with_for_update(skip_locked=True)
            candidate = (await self.session.execute(query)).scalar_one_or_none()
            if candidate is None:
                raise DeviceUnavailableError(
                    f"No available units for device model {device_model_id}"
                )
            # READ COMMITTED gives this statement a fresh snapshot after the lock.
            recheck = available.where(DeviceUnitRow.id == candidate)
            if (await self.session.execute(recheck)).scalar_one_or_none() is not None:
                return candidate
            available = available.where(DeviceUnitRow.id != candidate)
