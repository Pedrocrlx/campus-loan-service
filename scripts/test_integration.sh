#!/bin/sh
# Use a private, disposable PostgreSQL instance, including in CI.
set -eu
password=$(openssl rand -hex 24)
container=$(docker run --rm -d -p 127.0.0.1::5432 -e POSTGRES_PASSWORD="$password" postgres:17)
trap 'docker stop -t 2 "$container" >/dev/null' EXIT
port=$(docker port "$container" 5432/tcp | cut -d: -f2)
for attempt in $(seq 1 60); do
    if docker exec "$container" pg_isready -h 127.0.0.1 -U postgres >/dev/null; then
        break
    fi
    sleep 1
done
export TEST_DATABASE_URL="postgresql://postgres:$password@127.0.0.1:$port/postgres"
export DATABASE_URL="postgresql+psycopg://postgres:$password@127.0.0.1:$port/postgres"
uv run --locked alembic upgrade head
uv run --locked pytest tests/test_postgresql_reservations.py -v --cov=src --cov-report=term-missing "$@"
