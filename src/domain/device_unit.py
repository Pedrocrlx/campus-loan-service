"""Represent physical device units in the loan inventory."""

from dataclasses import dataclass
from uuid import UUID


@dataclass(frozen=True)
class DeviceUnits:
    """Represent a single physical unit of a catalog device model.

    Attributes:
        id: Unique identifier of the physical unit.
        device_model_id: Identifier of the associated device model in the catalog.
    """

    id: UUID
    device_model_id: UUID
