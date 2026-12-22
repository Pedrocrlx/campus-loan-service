"""Check which database errors mean a unit is already reserved."""

from contextlib import asynccontextmanager
from unittest.mock import AsyncMock, Mock
from uuid import uuid4

import pytest
from httpx import ASGITransport, AsyncClient
from psycopg.errors import ForeignKeyViolation, UniqueViolation
from sqlalchemy.exc import IntegrityError, InterfaceError, OperationalError
from sqlalchemy.exc import TimeoutError as PoolTimeout
from sqlalchemy.ext.asyncio import AsyncSession
from src.adapters.postgresql.loan_repository import PostgreSQLLoanRepository
from src.errors import ActiveStudentModelLoanError, DeviceUnavailableError
from src.main import app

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


@pytest.mark.parametrize(
    ("constraint", "expected_error"),
    [
        ("uq_loans_active_unit", DeviceUnavailableError),
        ("uq_active_loan_student_model", ActiveStudentModelLoanError),
    ],
)
async def test_reservation_conflict_is_mapped_to_domain_error(
    constraint: str, expected_error: type[Exception]
) -> None:
    """Map each active-loan uniqueness conflict to its corresponding domain error.

    Args:
        constraint: PostgreSQL constraint violated when saving the reservation.
        expected_error: Domain error raised for the constraint violation.
    """
    repository, error = repository_that_fails_on_save(UniqueViolation, constraint)

    with pytest.raises(expected_error) as caught:
        await repository.reserve_available_unit("student", uuid4())

    assert caught.value.__cause__ is error


@pytest.mark.parametrize(
    ("database_error", "constraint"),
    [
        (UniqueViolation, "loans_pkey"),
        (ForeignKeyViolation, "fk_loans_unit_model"),
    ],
)
async def test_reservation_keeps_unrelated_database_errors(database_error, constraint):
    repository, error = repository_that_fails_on_save(database_error, constraint)

    with pytest.raises(IntegrityError) as caught:
        await repository.reserve_available_unit("student", uuid4())

    assert caught.value is error


@pytest.mark.parametrize("fail_on_commit", [False, True])
@pytest.mark.parametrize(
    "error",
    [
        OperationalError(None, None, OSError()),
        InterfaceError(None, None, OSError()),
        PoolTimeout(),
        TimeoutError(),
    ],
)
async def test_database_failure_returns_temporary_unavailability(
    monkeypatch: pytest.MonkeyPatch,
    fail_on_commit: bool,
    error: Exception,
) -> None:
    """Return a safe HTTP 503 response when the database fails.

    Args:
        monkeypatch: Fixture for replacing the database session factory.
        fail_on_commit: Whether the failure occurs during transaction commit.
        error: Exception raised by the database operation.
    """
    session = AsyncMock(spec=AsyncSession)
    session.__aenter__.return_value = session
    if fail_on_commit:
        session.execute.return_value = Mock()
        session.execute.return_value.scalar_one_or_none.return_value = uuid4()
        session.begin.return_value.__aexit__.side_effect = error
    else:
        session.execute.side_effect = error
    monkeypatch.setattr(
        app.state, "sessions", Mock(return_value=session), raising=False
    )
    async with AsyncClient(
        transport=ASGITransport(app=app, raise_app_exceptions=False),
        base_url="http://test",
    ) as api:
        response = await api.post(
            "/loan", json={"student_id": "student", "device_model_id": str(uuid4())}
        )

    assert response.status_code == 503
    assert response.json() == {
        "message": "Reservation could not be confirmed. Check your reservations before retrying."
    }
    session.begin.assert_called_once()
    session.begin.return_value.__aexit__.assert_awaited_once()
    if not fail_on_commit:
        session.execute.assert_awaited_once()


async def test_skips_candidate_that_becomes_occupied_before_lock() -> None:
    """Retry selection when a candidate becomes occupied before it is locked."""
    first, second = uuid4(), uuid4()
    session = AsyncMock(spec=AsyncSession)
    session.execute.return_value = Mock()
    session.execute.return_value.scalar_one_or_none.side_effect = [
        first,
        None,
        second,
        second,
    ]
    repository = PostgreSQLLoanRepository(session)

    loan = await repository.reserve_available_unit("student", uuid4())

    assert loan.device_unit_id == second
    session.add.assert_called_once()
    assert session.add.call_args.args[0].device_unit_id == second
