"""Expose the Loan Service HTTP application."""

import logging
import os
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI
from sqlalchemy.ext.asyncio import async_sessionmaker
from src.adapters.http.exception_handlers import (
    active_student_model_loan_handler,
    device_model_available_handler,
    device_model_not_found_handler,
    device_unavailable_handler,
    pending_waitlist_subscription_handler,
    reservation_unavailable_handler,
    unknown_student_handler,
)
from src.adapters.http.routes import router
from src.adapters.postgresql.identity import database_engine
from src.config.logging import configure_logging
from src.errors import (
    ActiveStudentModelLoanError,
    DeviceModelAvailableError,
    DeviceModelNotFoundError,
    DeviceUnavailableError,
    PendingWaitlistSubscriptionError,
    ReservationUnavailableError,
    UnknownStudentError,
)

logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    """Manage the database engine for the application lifespan.

    Args:
        app: Application that owns the database session factory.

    Yields:
        Control to the server while it handles requests.
    """
    configure_logging()
    async with database_engine(
        os.getenv("DATABASE_URL", "postgresql+psycopg://"), os.getenv("AZURE_CLIENT_ID")
    ) as engine:
        app.state.sessions = async_sessionmaker(engine)
        logger.info("Loan Service started")
        yield
    logger.info("Loan Service stopped")


app = FastAPI(title="Campus Loan Service", lifespan=lifespan)
app.add_exception_handler(
    ActiveStudentModelLoanError, active_student_model_loan_handler
)
app.add_exception_handler(
    DeviceUnavailableError,
    device_unavailable_handler,
)
app.add_exception_handler(UnknownStudentError, unknown_student_handler)
app.add_exception_handler(ReservationUnavailableError, reservation_unavailable_handler)
app.add_exception_handler(DeviceModelNotFoundError, device_model_not_found_handler)
app.add_exception_handler(DeviceModelAvailableError, device_model_available_handler)
app.add_exception_handler(
    PendingWaitlistSubscriptionError, pending_waitlist_subscription_handler
)
app.include_router(router)
