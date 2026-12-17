"""Check the availability returned by each use case."""

from uuid import uuid4

import pytest
from src.application.ports.device_unit_repository import (
    DeviceModelAvailability,
    DeviceUnitAvailability,
)
from src.application.use_cases.count_device_model_avaiability import CountDeviceModel
from src.application.use_cases.list_device_unit_availability import (
    ListDeviceUnitAvailability,
)

pytestmark = pytest.mark.anyio


class FakeInventory:
    def __init__(self):
        self.units = []
        self.model_counts = []

    async def list_availability(self):
        return self.units

    async def list_availability_by_model(self):
        return self.model_counts


async def test_empty_inventory_returns_an_empty_list():
    inventory = FakeInventory()

    units = await ListDeviceUnitAvailability(inventory).execute()

    assert units == []


async def test_list_shows_available_and_unavailable_units():
    # Arrange
    inventory = FakeInventory()
    model_id = uuid4()
    free = DeviceUnitAvailability(uuid4(), model_id, available=True)
    reserved = DeviceUnitAvailability(uuid4(), model_id, available=False)
    inventory.units = [free, reserved]

    # Act
    units = await ListDeviceUnitAvailability(inventory).execute()

    # Assert
    assert units == [free, reserved]


async def test_model_counts_include_models_with_no_available_units():
    inventory = FakeInventory()
    empty = DeviceModelAvailability(uuid4(), available_count=0)
    single = DeviceModelAvailability(uuid4(), available_count=1)
    multiple = DeviceModelAvailability(uuid4(), available_count=3)
    inventory.model_counts = [empty, single, multiple]

    counts = await CountDeviceModel(inventory).execute()

    assert counts == [empty, single, multiple]
