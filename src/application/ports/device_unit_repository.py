"""Define the outbound port for reading device unit availability."""

from typing import Protocol
from uuid import UUID


class DeviceUnitRepository(Protocol):
    """Provide inventory queries required by the application."""

    async def count_available_by_model(self, device_model_id: UUID) -> int:
        """Count units of a device model currently eligible for reservation.

        Args:
            device_model_id: Identifier of the catalog device model.

        Returns:
            The current number of eligible units, or zero when none exist.
        """
        ...
