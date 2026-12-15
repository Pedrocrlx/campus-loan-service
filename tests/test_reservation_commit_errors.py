"""Verify error handling when a reservation transaction commits."""

import asyncio
from unittest.mock import AsyncMock, Mock
from uuid import uuid4

import pytest
from psycopg.errors import ForeignKeyViolation, UniqueViolation
from sqlalchemy import Result
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession
from src.adapters.postgresql.loan_repository import PostgreSQLLoanRepository
from src.errors import DeviceUnavailableError


@pytest.mark.parametrize(
    ("violation", "constraint", "expected_error"),
    [
        (UniqueViolation, "uq_loans_active_unit", DeviceUnavailableError),
        (UniqueViolation, "loans_pkey", IntegrityError),
        (ForeignKeyViolation, "loans_student_id_fkey", IntegrityError),
    ],
)
def test_reservation_commit_translates_only_active_loan_conflicts(
    violation: type[UniqueViolation | ForeignKeyViolation],
    constraint: str,
    expected_error: type[Exception],
) -> None:
    """Translate active loan conflicts and preserve unrelated database errors."""
    session = AsyncMock(spec=AsyncSession)
    session.execute.return_value = Mock(spec=Result)
    session.execute.return_value.scalar_one_or_none.return_value = uuid4()
    original = Mock(spec=violation)
    original.diag.constraint_name = constraint
    error = IntegrityError(None, None, original)
    session.begin.return_value.__aexit__.side_effect = error

    repository = PostgreSQLLoanRepository(session)
    with pytest.raises(expected_error) as caught:
        asyncio.run(repository.reserve_available_unit("student", uuid4()))

    session.add.assert_called_once()
    if expected_error is DeviceUnavailableError:
        assert caught.value.__cause__ is error
    else:
        assert caught.value is error
