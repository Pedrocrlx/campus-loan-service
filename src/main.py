"""Expose the Loan Service HTTP application."""

import os
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from sqlalchemy.ext.asyncio import async_sessionmaker
from src.adapters.http.schemas import CreateReservationRequest
from src.adapters.postgresql.device_unit_repository import (
    PostgreSQLDeviceUnitRepository,
)
from src.adapters.postgresql.identity import database_engine
from src.adapters.postgresql.loan_repository import PostgreSQLLoanRepository
from src.application.ports.device_unit_repository import DeviceModelAvailability
from src.application.use_cases.count_device_model_avaiability import CountDeviceModel
from src.application.use_cases.list_device_unit_availability import (
    DeviceUnitAvailability,
    ListDeviceUnitAvailability,
)
from src.application.use_cases.reserve_device import ReserveDevice
from src.domain.loan import Loan


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    """Manage the database engine for the application lifespan.

    Args:
        app: Application that owns the database session factory.

    Yields:
        Control to the server while it handles requests.
    """
    async with database_engine(
        os.getenv("DATABASE_URL", "postgresql+psycopg://"), os.getenv("AZURE_CLIENT_ID")
    ) as engine:
        app.state.sessions = async_sessionmaker(engine)
        yield


app = FastAPI(title="Campus Loan Service", lifespan=lifespan)


@app.get("/health")
async def health_check() -> dict[str, str]:
    """Report that the API is running."""
    return {"status": "ok"}


@app.get("/device-unit/availability")
async def list_device_unit_availability(
    request: Request,
) -> list[DeviceUnitAvailability]:
    """List physical device units and their current availability.

    Args:
        request: Request providing access to the application session factory.

    Returns:
        One availability record per physical unit.
    """
    async with request.app.state.sessions() as session:
        repository = PostgreSQLDeviceUnitRepository(session)
        return await ListDeviceUnitAvailability(repository).execute()


@app.get("/device-model/availability")
async def list_device_model_availability(
    request: Request,
) -> list[DeviceModelAvailability]:
    """List physical device units and their current availability.

    Args:
        request: Request providing access to the application session factory.

    Returns:
        One availability record per physical unit.
    """
    async with request.app.state.sessions() as session:
        repository = PostgreSQLDeviceUnitRepository(session)
        return await CountDeviceModel(repository).execute()


@app.post("/loan", status_code=201)
async def create_reservation(request: Request, body: CreateReservationRequest) -> Loan:
    """Reserve an available unit of the requested model for an existing student.

    Args:
        request: Request providing access to the application session factory.
        body: Student identifier and requested device model identifier.

    Returns:
        The saved loan with the assigned unit and a deadline 48 hours after
        reservation.

    Raises:
        DeviceUnavailableError: If no unit can be reserved for the requested model.
        InvalidLoanError: If the student identifier is blank.
    """
    async with request.app.state.sessions() as session:
        repository = PostgreSQLLoanRepository(session)
        use_case = ReserveDevice(repository)
        return await use_case.execute(
            student_id=body.student_id,
            device_model_id=body.device_model_id,
        )
