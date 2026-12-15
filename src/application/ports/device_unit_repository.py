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


@dataclass(frozen=True)
class DeviceModelAvailability:
    """Describe the available physical unit count for a model.

    Attributes:
        device_model_id: Identifier of the catalog model.
        available_count: Number of available physical units, which may be zero.
    """

    device_model_id: UUID
    available_count: int


class DeviceUnitRepository(Protocol):
    """Provide inventory queries required by the application."""

    async def list_availability_by_model(self) -> list[DeviceModelAvailability]:
        """Count available units for each model represented in inventory.

        Returns:
            Available unit count per inventory model, including zero counts.
        """
        ...

    async def list_availability(self) -> list[DeviceUnitAvailability]:
        """List physical units and their current availability.

        Returns:
            The availability of each physical unit.
        """
        ...
