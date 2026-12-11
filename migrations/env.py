"""Run Alembic migrations for the Loan Service database."""

import os

from alembic import context
from sqlalchemy import create_engine, pool
from sqlalchemy.engine import Connection
from src.infrastructure.postgresql.models import Base


def run_migrations(connection: Connection) -> None:
    """Apply migrations through an existing PostgreSQL connection.

    Args:
        connection: Connection to the target database and schema.
    """
    context.configure(connection=connection, target_metadata=Base.metadata)
    with context.begin_transaction():
        context.run_migrations()


if context.is_offline_mode():
    context.configure(dialect_name="postgresql", target_metadata=Base.metadata)
    with context.begin_transaction():
        context.run_migrations()
elif connection := context.config.attributes.get("connection"):
    run_migrations(connection)
else:
    engine = create_engine(os.environ["DATABASE_URL"], poolclass=pool.NullPool)
    try:
        with engine.connect() as migration_connection:
            run_migrations(migration_connection)
    finally:
        engine.dispose()
