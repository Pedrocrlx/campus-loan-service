"""Check reservations and availability using PostgreSQL."""

import asyncio
import os
from collections.abc import Callable
from datetime import datetime, timedelta
from urllib.parse import urlsplit
from uuid import UUID, uuid4

import psycopg
import pytest
from httpx import ASGITransport, AsyncClient, Response
from psycopg.errors import UniqueViolation
from psycopg.rows import dict_row
from sqlalchemy import text
from src import main

pytestmark = pytest.mark.anyio


@pytest.fixture
def db():
    url = os.getenv("TEST_DATABASE_URL")
    if not url:
        pytest.skip("Run make test-integration to start PostgreSQL 17")
    with psycopg.connect(url, autocommit=True, row_factory=dict_row) as connection:
        yield connection


@pytest.fixture
async def api(db, monkeypatch):
    url = os.environ["TEST_DATABASE_URL"].replace(
        "postgresql://", "postgresql+psycopg://", 1
    )
    monkeypatch.setenv("DATABASE_URL", url)
    monkeypatch.delenv("AZURE_CLIENT_ID", raising=False)
    monkeypatch.setattr(main, "configure_logging", lambda: None)
    async with main.app.router.lifespan_context(main.app):
        transport = ASGITransport(app=main.app, raise_app_exceptions=False)
        async with AsyncClient(transport=transport, base_url="http://test") as client:
            yield client


def add_student(db):
    student = str(uuid4())
    db.execute(
        "INSERT INTO students (id,email) VALUES (%s,%s)",
        (student, f"{student}@example.test"),
    )
    return student


def add_unit(db, model):
    unit = uuid4()
    db.execute(
        "INSERT INTO device_units (id,device_model_id) VALUES (%s,%s)", (unit, model)
    )
    return unit


def add_loan(
    db: psycopg.Connection[dict[str, object]], student: str, unit: UUID, status: str
) -> None:
    """Insert a loan for the requested student, unit, and status.

    Args:
        db: PostgreSQL connection used to insert the loan.
        student: Identifier of the borrowing student.
        unit: Identifier of the assigned physical unit.
        status: Loan lifecycle status to persist.
    """
    db.execute(
        """
        INSERT INTO loans (
            id,student_id,device_unit_id,device_model_id,status,
            reserved_at,due_at,collected_at,returned_at
        )
        VALUES (%s,%s,%s,(SELECT device_model_id FROM device_units WHERE id=%s),
                %s,now(),now()+interval '48 hours',
                CASE WHEN %s THEN now() END, CASE WHEN %s THEN now() END)
        """,
        (
            uuid4(),
            student,
            unit,
            unit,
            status,
            status != "reserved",
            status == "returned",
        ),
    )


def get_loans_for_unit(db, unit):
    return db.execute(
        "SELECT * FROM loans WHERE device_unit_id = %s", (unit,)
    ).fetchall()


async def reserve(api, student, model):
    return await api.post(
        "/loan", json={"student_id": student, "device_model_id": str(model)}
    )


async def get_available_counts(api):
    response = await api.get("/device-model/availability")
    assert response.status_code == 200
    counts = {}
    for model in response.json():
        counts[model["device_model_id"]] = model["available_count"]
    return counts


async def test_reservation_saves_the_loan_and_returns_201(api, db):
    # Arrange
    student = add_student(db)
    model = uuid4()
    unit = add_unit(db, model)

    # Act
    response = await reserve(api, student, model)

    # Assert
    assert response.status_code == 201
    body = response.json()
    assert body["student_id"] == student
    assert body["device_unit_id"] == str(unit)
    assert body["status"] == "reserved"
    assert body["collected_at"] is None
    assert body["returned_at"] is None

    reserved_at = datetime.fromisoformat(body["reserved_at"])
    due_at = datetime.fromisoformat(body["due_at"])
    assert due_at == reserved_at + timedelta(hours=48)

    saved_loans = get_loans_for_unit(db, unit)
    assert len(saved_loans) == 1
    saved = saved_loans[0]
    assert str(saved["id"]) == body["id"]
    assert saved["student_id"] == student
    assert saved["status"] == "reserved"
    assert saved["reserved_at"] == reserved_at
    assert saved["due_at"] == due_at
    assert saved["collected_at"] is None
    assert saved["returned_at"] is None


async def test_free_and_returned_units_are_available(api, db):
    model = uuid4()
    free = add_unit(db, model)
    reserved = add_unit(db, model)
    collected = add_unit(db, model)
    returned = add_unit(db, model)
    add_loan(db, add_student(db), reserved, "reserved")
    add_loan(db, add_student(db), collected, "collected")
    add_loan(db, add_student(db), returned, "returned")

    response = await api.get("/device-unit/availability")

    assert response.status_code == 200
    available = {}
    for unit in response.json():
        if unit["device_model_id"] == str(model):
            available[unit["device_unit_id"]] = unit["available"]

    assert available[str(free)] is True
    assert available[str(returned)] is True
    assert available[str(reserved)] is False
    assert available[str(collected)] is False


async def test_api_counts_available_units_for_each_model(api, db):
    laptop = uuid4()
    tablet = uuid4()
    add_unit(db, laptop)
    returned = add_unit(db, laptop)
    reserved = add_unit(db, laptop)
    collected = add_unit(db, laptop)
    last_tablet = add_unit(db, tablet)
    add_loan(db, add_student(db), returned, "returned")
    add_loan(db, add_student(db), reserved, "reserved")
    add_loan(db, add_student(db), collected, "collected")
    add_loan(db, add_student(db), last_tablet, "reserved")

    counts = await get_available_counts(api)

    assert counts[str(laptop)] == 2
    assert counts[str(tablet)] == 0


async def test_student_cannot_reserve_an_occupied_unit(api, db):
    model = uuid4()
    unit = add_unit(db, model)
    add_loan(db, add_student(db), unit, "reserved")
    original_loans = get_loans_for_unit(db, unit)

    response = await reserve(api, add_student(db), model)

    assert response.status_code == 409
    assert response.json() == {"message": "No units available for this device model."}
    assert get_loans_for_unit(db, unit) == original_loans


async def test_reserving_a_model_without_units_returns_409(api, db):
    student = add_student(db)
    unknown_model = uuid4()

    response = await reserve(api, student, unknown_model)

    assert response.status_code == 409
    assert response.json() == {"message": "No units available for this device model."}
    loans = db.execute(
        "SELECT id FROM loans WHERE student_id=%s", (student,)
    ).fetchall()
    assert loans == []


async def test_unknown_student_does_not_block_the_next_reservation(
    api: AsyncClient, db: psycopg.Connection[dict[str, object]]
) -> None:
    """Verify an unknown student cannot prevent a later valid reservation.

    Args:
        api: Client for the application under test.
        db: PostgreSQL connection used to inspect persisted loans.
    """
    model = uuid4()
    unit = add_unit(db, model)
    await check_unknown_student(api, db, model, unit)

    success = await reserve(api, add_student(db), model)
    assert success.status_code == 201
    assert UUID(success.json()["device_unit_id"]) == unit


async def check_unknown_student(
    api: AsyncClient, db: psycopg.Connection[dict[str, object]], model: UUID, unit: UUID
) -> None:
    """Verify that a failed reservation leaves the unit free.

    Args:
        api: Client for the reservation API.
        db: Connection used to check for persisted loans.
        model: Model requested by the unknown student.
        unit: Only unit for this model.
    """
    failure = await reserve(api, str(uuid4()), model)
    assert failure.status_code == 422
    assert failure.json() == {"message": "Student does not exist."}
    assert get_loans_for_unit(db, unit) == []


def test_database_rejects_two_active_loans_for_the_same_unit(db):
    unit = add_unit(db, uuid4())
    add_loan(db, add_student(db), unit, "collected")
    original = get_loans_for_unit(db, unit)
    with pytest.raises(UniqueViolation) as error, db.transaction():
        add_loan(db, add_student(db), unit, "reserved")
    assert error.value.diag.constraint_name == "uq_loans_active_unit"
    assert get_loans_for_unit(db, unit) == original


async def test_only_one_student_can_reserve_the_last_unit(
    api: AsyncClient,
    db: psycopg.Connection[dict[str, object]],
    record_property: Callable[[str, object], None],
) -> None:
    """Verify twenty concurrent requests produce exactly one reservation.

    Args:
        api: Client for the application under test.
        db: PostgreSQL connection used to inspect persisted loans.
        record_property: Pytest fixture recording test evidence.
    """
    model = uuid4()
    unit = add_unit(db, model)
    students = [add_student(db) for _ in range(20)]
    await check_reservation_race(api, db, model, unit, students, record_property)


async def test_qa_reservations(
    request: pytest.FixtureRequest, record_property: Callable[[str, object], None]
) -> None:
    """Verify rollback and concurrent reservations through the QA API.

    Args:
        request: Pytest request used to verify explicit test selection.
        record_property: Pytest fixture recording test evidence.
    """
    url = os.getenv("QA_APP_URL")
    node_id = request.node.nodeid.partition("[")[0]
    if not url or request.config.args != [node_id]:
        pytest.skip("Set QA_APP_URL and select the QA test by its node ID")
    target = urlsplit(url)
    assert target.scheme == "https"
    assert target.hostname and target.hostname.startswith("campus-loan-qa.")
    assert target.hostname.endswith(".azurecontainerapps.io")
    with psycopg.connect("", autocommit=True, row_factory=dict_row) as db:
        assert db.info.host == "campus-loan-qa-psql.postgres.database.azure.com"
        assert db.info.dbname == "loan-data"
        async with AsyncClient(base_url=url, timeout=30) as api:
            model = uuid4()
            with db.transaction():
                unit = add_unit(db, model)
                students = [add_student(db) for _ in range(20)]
            try:
                await check_unknown_student(api, db, model, unit)
                await check_reservation_race(
                    api, db, model, unit, students, record_property
                )
            finally:
                with db.transaction():
                    db.execute(
                        "DELETE FROM loans WHERE device_unit_id=%s "
                        "AND device_model_id=%s AND student_id=ANY(%s)",
                        (unit, model, students),
                    )
                    db.execute(
                        "DELETE FROM device_units WHERE id=%s AND device_model_id=%s",
                        (unit, model),
                    )
                    db.execute("DELETE FROM students WHERE id=ANY(%s)", (students,))


async def check_reservation_race(
    api: AsyncClient,
    db: psycopg.Connection[dict[str, object]],
    model: UUID,
    unit: UUID,
    students: list[str],
    record_property: Callable[[str, object], None],
) -> None:
    """Confirm exactly one reservation wins the last available unit.

    Args:
        api: Client for the reservation API.
        db: Connection used to inspect persisted loans.
        model: Device model shared by all requests.
        unit: Only unit available for this model.
        students: Twenty students competing for the unit.
        record_property: Pytest fixture recording test evidence.
    """
    start_together = asyncio.Barrier(len(students))

    async def request_loan(student: str) -> Response:
        """Send a reservation after all students are ready.

        Args:
            student: Identifier of the requesting student.

        Returns:
            The HTTP response to the reservation request.
        """
        await start_together.wait()
        return await reserve(api, student, model)

    # Act
    async with asyncio.timeout(10):
        responses = await asyncio.gather(
            *(request_loan(student) for student in students)
        )

    # Assert
    statuses = sorted(response.status_code for response in responses)
    loans = get_loans_for_unit(db, unit)
    record_property("statuses", str(statuses))
    record_property("saved_loans", len(loans))
    assert statuses == [201] + [409] * 19
    assert len(loans) == 1

    saved = loans[0]
    assert saved["status"] == "reserved"
    winner_index = next(
        i for i, response in enumerate(responses) if response.status_code == 201
    )
    winner = responses[winner_index].json()
    assert saved["student_id"] == students[winner_index]
    assert str(saved["id"]) == winner["id"]
    assert winner["student_id"] == students[winner_index]
    assert winner["device_unit_id"] == str(unit)

    counts = await get_available_counts(api)
    assert counts[str(model)] == 0


@pytest.mark.parametrize("status", ["reserved", "collected"])
async def test_student_cannot_reserve_same_model_with_active_loan(
    api: AsyncClient, db: psycopg.Connection[dict[str, object]], status: str
) -> None:
    """Reject another reservation while the student's loan for the model is active.

    Args:
        api: Client for the application under test.
        db: PostgreSQL connection used to inspect persisted loans.
        status: Status of the existing active loan.
    """
    model = uuid4()
    student = add_student(db)
    unit = add_unit(db, model)
    spare = add_unit(db, model)
    add_loan(db, student, unit, status)
    original = get_loans_for_unit(db, unit)

    duplicate = await reserve(api, student, model)

    assert duplicate.status_code == 409
    assert duplicate.json() == {
        "message": "Student already has an active loan for this model."
    }
    assert get_loans_for_unit(db, unit) == original
    assert get_loans_for_unit(db, spare) == []

    success = await reserve(api, add_student(db), model)
    assert success.status_code == 201
    assert UUID(success.json()["device_unit_id"]) == spare


async def test_student_can_reserve_different_models(
    api: AsyncClient, db: psycopg.Connection[dict[str, object]]
) -> None:
    """Allow active loans for different models for the same student.

    Args:
        api: Client for the application under test.
        db: PostgreSQL connection used to inspect persisted loans.
    """
    student = add_student(db)
    first, second = uuid4(), uuid4()
    first_unit = add_unit(db, first)
    second_unit = add_unit(db, second)

    first_reservation = await reserve(api, student, first)
    second_reservation = await reserve(api, student, second)

    assert first_reservation.status_code == 201
    assert UUID(first_reservation.json()["device_unit_id"]) == first_unit
    assert second_reservation.status_code == 201
    assert UUID(second_reservation.json()["device_unit_id"]) == second_unit


async def test_student_can_reserve_same_model_after_return(
    api: AsyncClient, db: psycopg.Connection[dict[str, object]]
) -> None:
    """Allow another reservation after the student's previous loan is returned.

    Args:
        api: Client for the application under test.
        db: PostgreSQL connection used to inspect persisted loans.
    """
    student = add_student(db)
    model = uuid4()
    unit = add_unit(db, model)
    add_loan(db, student, unit, "returned")

    response = await reserve(api, student, model)

    assert response.status_code == 201
    assert UUID(response.json()["device_unit_id"]) == unit
    loans = get_loans_for_unit(db, unit)
    assert {loan["student_id"] for loan in loans} == {student}
    assert {loan["status"] for loan in loans} == {"reserved", "returned"}
    assert len(loans) == 2


async def test_student_can_reserve_a_unit_after_the_lock_is_released(api, db):
    model = uuid4()
    student = add_student(db)
    unit = add_unit(db, model)

    # Another transaction holds the unit until this block ends.
    with db.transaction(force_rollback=True):
        db.execute("SELECT id FROM device_units WHERE id=%s FOR UPDATE", (unit,))
        async with asyncio.timeout(5):
            blocked = await reserve(api, student, model)
        assert blocked.status_code == 409

    retry = await reserve(api, student, model)
    assert retry.status_code == 201


async def test_reservation_succeeds_after_postgresql_lock_timeout_is_released(
    api: AsyncClient, db: psycopg.Connection[dict[str, object]]
) -> None:
    """Allow a later HTTP reservation after a PostgreSQL lock timeout and rollback.

    Args:
        api: Client for the application under test.
        db: PostgreSQL connection used to inspect persisted loans.
    """
    student = add_student(db)
    model = uuid4()
    unit = add_unit(db, model)

    # Return the configured connection to this test's fresh application pool.
    async with main.app.state.sessions.begin() as session:
        await session.execute(text("SET lock_timeout = '250ms'"))

    with db.transaction(force_rollback=True):
        # The loan's foreign key check waits for this lock during the insert.
        db.execute("SELECT id FROM students WHERE id=%s FOR UPDATE", (student,))
        async with asyncio.timeout(5):
            failure = await reserve(api, student, model)

        assert failure.status_code == 503
        assert failure.json() == {
            "message": (
                "Reservation could not be confirmed. "
                "Check your reservations before retrying."
            )
        }
        assert get_loans_for_unit(db, unit) == []

    async with asyncio.timeout(5):
        retry = await reserve(api, student, model)

    assert retry.status_code == 201
    assert UUID(retry.json()["device_unit_id"]) == unit
    loans = get_loans_for_unit(db, unit)
    assert len(loans) == 1
    assert str(loans[0]["id"]) == retry.json()["id"]
    assert loans[0]["student_id"] == student
    assert loans[0]["status"] == "reserved"


async def test_concurrent_reservations_for_same_student_and_model_create_one_loan(
    api: AsyncClient, db: psycopg.Connection[dict[str, object]]
) -> None:
    """Allow only one active loan when concurrent requests target the same student and model.

    Args:
        api: Client for the application under test.
        db: PostgreSQL connection used to inspect persisted loans.
    """
    student = add_student(db)
    model = uuid4()
    units = [add_unit(db, model) for _ in range(3)]

    async with asyncio.timeout(10):
        responses = await asyncio.gather(*(reserve(api, student, model) for _ in units))

    assert sorted(response.status_code for response in responses) == [201, 409, 409]
    winner = next(
        response.json() for response in responses if response.status_code == 201
    )
    loans = [loan for unit in units for loan in get_loans_for_unit(db, unit)]
    assert len(loans) == 1
    assert str(loans[0]["id"]) == winner["id"]
    assert str(loans[0]["device_unit_id"]) == winner["device_unit_id"]
    assert loans[0]["student_id"] == student
    assert loans[0]["status"] == "reserved"

    counts = await get_available_counts(api)
    assert counts[str(model)] == len(units) - 1
