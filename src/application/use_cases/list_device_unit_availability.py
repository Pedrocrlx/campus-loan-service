"""List availability for each physical device unit."""

from src.application.ports.device_unit_repository import (
    DeviceUnitAvailability,
    DeviceUnitRepository,
)


class ListDeviceUnitAvailability:
    """List the current availability of physical units."""

    def __init__(self, repository: DeviceUnitRepository) -> None:
        """Initialize the use case.

        Args:
            repository: Repository providing inventory availability.
        """
        self.repository = repository

    async def execute(self) -> list[DeviceUnitAvailability]:
        """Read availability for all physical units.

        Returns:
            The current availability of each unit.
        """
        return await self.repository.list_availability()
