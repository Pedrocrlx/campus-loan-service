"""Check what happens when a student tries to reserve a device."""

import logging
from datetime import UTC, datetime, timedelta
from uuid import uuid4

import pytest
from src.application.use_cases.reserve_device import ReserveDevice
from src.domain.loan import Loan, LoanStatus
from src.errors import DeviceUnavailableError

pytestmark = pytest.mark.anyio


class FakeLoanRepository:
    def __init__(self):
        self.available_units = {}
        self.loans = []

    async def reserve_available_unit(self, student_id, device_model_id):
        unit_id = self.available_units.pop(device_model_id)
        now = datetime(2026, 1, 1, tzinfo=UTC)
        loan = Loan(
            id=uuid4(),
            student_id=student_id,
            device_unit_id=unit_id,
            status=LoanStatus.reserved,
            reserved_at=now,
            due_at=now + timedelta(hours=48),
        )
        self.loans.append(loan)
        return loan


class FailingLoanRepository:
    def __init__(self, error):
        self.error = error

    async def reserve_available_unit(self, student_id, device_model_id):
        raise self.error


async def test_student_reserves_an_available_unit():
    # Arrange
    model_id = uuid4()
    unit_id = uuid4()
    repository = FakeLoanRepository()
    repository.available_units[model_id] = unit_id
    reserve_device = ReserveDevice(repository)

    # Act
    loan = await reserve_device.execute("student", model_id)

    # Assert
    assert loan.student_id == "student"
    assert loan.device_unit_id == unit_id
    assert repository.loans == [loan]


@pytest.mark.parametrize("error_type", [DeviceUnavailableError, TimeoutError])
async def test_failed_reservation_raises_an_error_without_logging_success(
    error_type, caplog
):
    error = error_type()
    repository = FailingLoanRepository(error)
    reserve_device = ReserveDevice(repository)
    caplog.set_level(logging.INFO)

    with pytest.raises(error_type) as caught:
        await reserve_device.execute("student", uuid4())

    assert caught.value is error
    assert "Reservation created" not in caplog.text
