"""List device units available using the supplied repository port."""

from uuid import UUID

from src.application.ports.device_unit_repository import (
    DeviceUnitRepository,
)


class GetDeviceUnitAvailability:
    """Get the device units available."""

    def __init__(self, repository: DeviceUnitRepository) -> None:
        """Initialize the use case with a device unit repository.

        Args:
            repository: The repository used to list device units availability.
        """
        self.repository: DeviceUnitRepository = repository

    async def execute(self, device_model_id: UUID) -> int:
        return await self.repository.count_available_by_model(device_model_id)
