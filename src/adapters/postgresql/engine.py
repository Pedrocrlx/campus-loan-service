"""Open PostgreSQL connections with the Container App managed identity."""

import asyncio
from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager

import psycopg
from azure.identity import ManagedIdentityCredential
from sqlalchemy.ext.asyncio import AsyncEngine, create_async_engine

POSTGRES_SCOPE = "https://ossrdbms-aad.database.windows.net/.default"


@asynccontextmanager
async def database_engine(
    url: str, client_id: str | None
) -> AsyncGenerator[AsyncEngine]:
    """Manage a pool of connections for the configured environment.

    Args:
        url: SQLAlchemy connection URL.
        client_id: Managed identity client ID for Azure deployments.

    Yields:
        The application database engine.
    """
    if client_id:
        credential = ManagedIdentityCredential(client_id=client_id)

        async def connect() -> psycopg.AsyncConnection:
            """Open a physical connection using a current Entra access token.

            Returns:
                A PostgreSQL connection authenticated with the managed identity.
            """
            token = await asyncio.to_thread(credential.get_token, POSTGRES_SCOPE)
            return await psycopg.AsyncConnection.connect(password=token.token)

        engine = create_async_engine(url, async_creator=connect, pool_pre_ping=True)
    else:
        credential = None
        engine = create_async_engine(url)
    try:
        yield engine
    finally:
        await engine.dispose()
        if credential:
            credential.close()
