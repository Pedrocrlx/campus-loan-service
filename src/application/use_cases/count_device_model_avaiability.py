"""Count availability for each device model."""

from src.application.ports.device_unit_repository import (
    DeviceModelAvailability,
    DeviceUnitRepository,
)


class CountDeviceModel:
    """Count available physical units per inventory model."""

    def __init__(self, repository: DeviceUnitRepository) -> None:
        """Initialize the use case.

        Args:
            repository: Repository providing inventory availability.
        """
        self.repository = repository

    async def execute(self) -> list[DeviceModelAvailability]:
        """Read available unit counts for inventory models.

        Returns:
            Available unit count per inventory model, including zero counts.
        """
        return await self.repository.list_availability_by_model()
