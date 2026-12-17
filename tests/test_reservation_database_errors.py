"""Check which database errors mean a unit is already reserved."""

from contextlib import asynccontextmanager
from unittest.mock import AsyncMock, Mock
from uuid import uuid4

import pytest
from psycopg.errors import ForeignKeyViolation, UniqueViolation
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession
from src.adapters.postgresql.loan_repository import PostgreSQLLoanRepository
from src.errors import DeviceUnavailableError

pytestmark = pytest.mark.anyio


def repository_that_fails_on_save(database_error, constraint):
    # The query finds a unit, but PostgreSQL rejects the loan at commit.
    cause = Mock(spec=database_error)
    cause.diag.constraint_name = constraint
    error = IntegrityError(None, None, cause)

    @asynccontextmanager
    async def transaction():
        yield
        raise error

    session = AsyncMock(spec=AsyncSession)
    session.begin = transaction
    session.execute.return_value = Mock()
    session.execute.return_value.scalar_one_or_none.return_value = uuid4()
    return PostgreSQLLoanRepository(session), error


async def test_unit_taken_by_another_student_is_unavailable():
    repository, error = repository_that_fails_on_save(
        UniqueViolation, "uq_loans_active_unit"
    )

    with pytest.raises(DeviceUnavailableError) as caught:
        await repository.reserve_available_unit("student", uuid4())

    assert caught.value.__cause__ is error


@pytest.mark.parametrize(
    ("database_error", "constraint"),
    [
        (UniqueViolation, "loans_pkey"),
        (ForeignKeyViolation, "loans_student_id_fkey"),
    ],
)
async def test_reservation_keeps_unrelated_database_errors(database_error, constraint):
    repository, error = repository_that_fails_on_save(database_error, constraint)

    with pytest.raises(IntegrityError) as caught:
        await repository.reserve_available_unit("student", uuid4())

    assert caught.value is error
