"""Expose the Loan Service HTTP application."""

import os
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI
from sqlalchemy.ext.asyncio import async_sessionmaker
from src.adapters.http.routes import router
from src.adapters.postgresql.identity import database_engine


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
app.include_router(router)
