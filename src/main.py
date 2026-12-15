"""Expose the Loan Service HTTP application."""

import os
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from sqlalchemy.ext.asyncio import async_sessionmaker
from src.adapters.postgresql.device_unit_repository import (
    PostgreSQLDeviceUnitRepository,
)
from src.adapters.postgresql.identity import database_engine
from src.application.ports.device_unit_repository import DeviceModelAvailability
from src.application.use_cases.count_device_model_avaiability import CountDeviceModel
from src.application.use_cases.list_device_unit_availability import (
    DeviceUnitAvailability,
    ListDeviceUnitAvailability,
)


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
