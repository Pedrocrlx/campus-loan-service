"""Read device unit availability from PostgreSQL."""

import sqlalchemy as sa
from sqlalchemy.ext.asyncio import AsyncSession
from src.adapters.postgresql.models import DeviceUnitRow, LoanRow
from src.application.ports.device_unit_repository import (
    DeviceModelAvailability,
    DeviceUnitAvailability,
)
from src.domain.loan import LoanStatus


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

    async def list_availability_by_model(self) -> list[DeviceModelAvailability]:
        """Count available units for each model represented in inventory.

        Returns:
            Available unit count per inventory model, including zero counts.
        """
        query = (
            sa.select(
                DeviceUnitRow.device_model_id,
                sa.func.count()
                .filter(~self._active_loan_exists())
                .label("available_count"),
            )
            .group_by(DeviceUnitRow.device_model_id)
            .order_by(DeviceUnitRow.device_model_id)
        )

        rows = (await self.session.execute(query)).all()
        return [DeviceModelAvailability(*row) for row in rows]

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
