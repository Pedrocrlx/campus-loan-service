"""Define the outbound port for reading device unit availability."""

from dataclasses import dataclass
from typing import Protocol
from uuid import UUID


@dataclass(frozen=True)
class DeviceUnitAvailability:
    """Describe the current availability of a physical device unit.

    Attributes:
        device_unit_id: Identifier of the physical unit.
        device_model_id: Identifier of the catalog model.
        available: Whether the unit has no active loan.
    """

    device_unit_id: UUID
    device_model_id: UUID
    available: bool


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

    async def list_availability(self) -> list[DeviceUnitAvailability]:
        """List physical units and their current availability.

        Returns:
            The availability of each physical unit.
        """
        ...
