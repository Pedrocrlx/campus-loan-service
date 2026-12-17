"""Check the responses students receive from the API."""

from contextlib import nullcontext
from uuid import uuid4

import pytest
from httpx import ASGITransport, AsyncClient
from src.adapters.http import routes
from src.errors import DeviceUnavailableError
from src.main import app

pytestmark = pytest.mark.anyio


class EmptyInventory:
    def __init__(self):
        self.reservation_attempts = 0

    async def reserve_available_unit(self, student_id, device_model_id):
        self.reservation_attempts += 1
        raise DeviceUnavailableError()


@pytest.fixture
def inventory():
    return EmptyInventory()


@pytest.fixture
async def api(monkeypatch, inventory):
    # The route normally opens a session and creates a PostgreSQL repository.
    monkeypatch.setattr(app.state, "sessions", nullcontext, raising=False)
    monkeypatch.setattr(routes, "PostgreSQLLoanRepository", lambda session: inventory)
    async with AsyncClient(
        transport=ASGITransport(app=app), base_url="http://test"
    ) as client:
        yield client


async def test_health_endpoint_returns_200_and_ok(api):
    response = await api.get("/health")

    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


@pytest.mark.parametrize(
    ("request_body", "invalid_field"),
    [
        ({"student_id": "student"}, "device_model_id"),
        ({"device_model_id": str(uuid4())}, "student_id"),
        ({"student_id": "student", "device_model_id": "bad"}, "device_model_id"),
    ],
)
async def test_invalid_loan_request_returns_422_without_reserving(
    api, inventory, request_body, invalid_field
):
    response = await api.post("/loan", json=request_body)

    assert response.status_code == 422
    error = response.json()["detail"][0]
    assert error["loc"] == ["body", invalid_field]
    assert inventory.reservation_attempts == 0


async def test_loan_request_without_available_units_returns_409(api):
    request_body = {"student_id": "student", "device_model_id": str(uuid4())}

    response = await api.post("/loan", json=request_body)

    assert response.status_code == 409
    assert response.json() == {"message": "No units available for this device model."}
