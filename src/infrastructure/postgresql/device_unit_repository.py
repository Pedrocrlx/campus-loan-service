"""Read device unit availability from PostgreSQL."""

from uuid import UUID

import sqlalchemy as sa
from sqlalchemy.ext.asyncio import AsyncSession
from src.application.ports.device_unit_repository import DeviceUnitAvailability
from src.domain.loan import LoanStatus
from src.infrastructure.postgresql.models import DeviceUnitRow, LoanRow


class PostgreSQLDeviceUnitRepository:
    """Query inventory availability using a PostgreSQL session."""

    def __init__(self, session: AsyncSession) -> None:
        """Initialize the repository.

        Args:
            session: Session used to query inventory.
        """
        self.session = session

    @staticmethod
    def _active_loan_exists() -> sa.Exists:
        """Build the active-loan predicate for a device unit.

        Returns:
            A correlated active-loan existence expression.
        """
        return (
            sa.select(1)
            .where(
                LoanRow.device_unit_id == DeviceUnitRow.id,
                LoanRow.status.in_((LoanStatus.reserved, LoanStatus.collected)),
            )
            .exists()
        )

    async def count_available_by_model(self, device_model_id: UUID) -> int:
        """Count available units for a model.

        Args:
            device_model_id: Identifier of the catalog model.

        Returns:
            Number of units without an active loan.
        """
        query = (
            sa.select(sa.func.count())
            .select_from(DeviceUnitRow)
            .where(
                DeviceUnitRow.device_model_id == device_model_id,
                ~self._active_loan_exists(),
            )
        )
        return (await self.session.execute(query)).scalar_one()

    async def list_availability(self) -> list[DeviceUnitAvailability]:
        """List all physical units with their current availability.

        Returns:
            Availability for each unit in identifier order.
        """
        query = sa.select(
            DeviceUnitRow.id,
            DeviceUnitRow.device_model_id,
            (~self._active_loan_exists()).label("available"),
        ).order_by(DeviceUnitRow.id)
        rows = (await self.session.execute(query)).all()
        return [DeviceUnitAvailability(*row) for row in rows]
