"""Verify physical unit availability and available counts by model."""

import asyncio
from unittest.mock import AsyncMock, Mock
from uuid import uuid4

import pytest
import sqlalchemy as sa
from sqlalchemy.ext.asyncio import AsyncSession
from src.adapters.postgresql.device_unit_repository import (
    PostgreSQLDeviceUnitRepository,
)
from src.adapters.postgresql.models import DeviceUnitRow, LoanRow
from src.application.ports.device_unit_repository import (
    DeviceModelAvailability,
    DeviceUnitAvailability,
)
from src.application.use_cases.count_device_model_avaiability import CountDeviceModel
from src.application.use_cases.list_device_unit_availability import (
    ListDeviceUnitAvailability,
)
from src.domain.loan import LoanStatus


def test_active_loan_predicate_matches_unreturned_loans() -> None:
    """Identify reserved and collected loans for the current physical unit."""
    expected = (
        sa.select(1)
        .where(
            LoanRow.device_unit_id == DeviceUnitRow.id,
            LoanRow.status.in_(
                [status for status in LoanStatus if status != LoanStatus.returned]
            ),
        )
        .exists()
    )

    assert PostgreSQLDeviceUnitRepository._active_loan_exists().compare(expected)


@pytest.mark.parametrize("available", [True, False])
def test_get_unit_availability_returns_unit_status(available: bool) -> None:
    """Return the availability status for a physical unit."""
    unit_id, model_id = uuid4(), uuid4()
    session = AsyncMock(spec=AsyncSession)
    session.execute.return_value = Mock(spec=sa.Result)
    session.execute.return_value.all.return_value = [(unit_id, model_id, available)]
    repository = PostgreSQLDeviceUnitRepository(session)

    units = asyncio.run(ListDeviceUnitAvailability(repository).execute())

    assert units == [DeviceUnitAvailability(unit_id, model_id, available)]
    query = session.execute.await_args.args[0]
    assert query.selected_columns.available.compare(
        (~repository._active_loan_exists()).label("available")
    )


def test_get_model_availability_returns_available_unit_count() -> None:
    """Return zero, one and multiple available units for distinct models."""
    empty, single, multiple = uuid4(), uuid4(), uuid4()
    session = AsyncMock(spec=AsyncSession)
    session.execute.return_value = Mock(spec=sa.Result)
    session.execute.return_value.all.return_value = [
        (empty, 0),
        (single, 1),
        (multiple, 3),
    ]
    repository = PostgreSQLDeviceUnitRepository(session)

    counts = asyncio.run(CountDeviceModel(repository).execute())

    assert counts == [
        DeviceModelAvailability(empty, 0),
        DeviceModelAvailability(single, 1),
        DeviceModelAvailability(multiple, 3),
    ]
    query = session.execute.await_args.args[0]
    assert query.whereclause is None
    assert query.selected_columns.available_count.compare(
        sa.func.count()
        .filter(~repository._active_loan_exists())
        .label("available_count")
    )
    assert query.compare(query.group_by(None).group_by(DeviceUnitRow.device_model_id))
