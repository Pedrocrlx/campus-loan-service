# campus-loan-service

Loan Service for the Campus IT Loan System.

See the [PostgreSQL data model](docs/postgresql-data-model.md) for the proposed
schema, ERD, and local inventory seed.

## Development setup

Install Python 3.14 or newer and uv, then run:

```sh
uv sync
```

This installs `fastapi[standard]`, including the FastAPI CLI and Uvicorn, into the
local `.venv` using `uv.lock`.

## Run locally

```sh
uv run fastapi dev
```

The development server listens on `http://127.0.0.1:8000`. Test the public health
check from another terminal:

Expected response: `{"status":"ok"}` with HTTP 200. This checks that the API is
running; it does not check database readiness or external dependencies.
Interactive API documentation is available at `http://127.0.0.1:8000/docs`.

`GET /device-units/availability` lists physical units and their current
availability. Availability can change before a reservation is made.

A student may have at most one active loan (`reserved` or `collected`) for a
given model. A second reservation returns HTTP 409; a returned loan permits a
new reservation, and active loans for different models are allowed.

## Tests

Run `make test` for the unit and HTTP tests. Both run without a database.

- **Unit tests** check the 48-hour deadline, student IDs, collection and return
  dates, and when a waitlist notification can be recorded. They also cover
  empty inventory, availability counts, successful reservations and failures
  such as timeouts or another student taking the unit.
- **HTTP tests** check that `GET /health` returns 200 and `POST /loan` returns
  422 for invalid fields, 409 when no unit is available, and 503 when the
  reservation cannot be confirmed.

Run `make test-integration` for the **PostgreSQL integration tests**. This
requires Docker and OpenSSL. The tests apply migrations to a temporary
PostgreSQL 17 database and check saved reservations, availability, rollback
after a failed reservation, HTTP 422 for an unknown student, and how the service
handles locked units.

One test sends 20 requests for the last unit at the same time. It checks that
one student receives 201, the other 19 receive 409, and the database contains
exactly one reservation matching the successful response.

## Logging

The API writes logs to stdout. Run `docker compose logs -f api` to follow them.

- `INFO` (default) logs startup, shutdown, successful reservations and requests
  rejected because no unit is available (HTTP 409).
- Set `LOGGING_HANDLER_LEVEL=DEBUG` to also see each reservation attempt.

Dedicated logs for database outages and unexpected errors are still pending,
along with request IDs and timings.

## Local PostgreSQL

Run the following commands to start the API and PostgreSQL 17, then apply the
migrations and SQL demo seed from the API container:

```sh
make up
make alembic-upgrade
```

Migrations do not run automatically at startup. The API listens on port 8000 by default;
set `API_PORT` to change the host port. The local defaults are documented in
[.env.example](.env.example). Set
`POSTGRES_PORT`, `POSTGRES_DB`, `POSTGRES_USER`, or
`POSTGRES_PASSWORD` to override the corresponding local setting.

Migration `0003` fails without deleting data if existing active loans violate
the student/model rule. Resolve those conflicts before retrying the migration.
Coordinate the application and migration deployment: older application versions
cannot write loans after this migration.

For commands run on the host, set `DATABASE_URL` to the SQLAlchemy URL using
the matching database name, user, password, and published port. With the Compose defaults:

```sh
export DATABASE_URL='postgresql+psycopg://campus_loan:campus_loan_local@127.0.0.1:5432/campus_loan'
```

Inside the API container, use `postgres:5432` as the database address instead
of `127.0.0.1` and the published host port.

The seed inserts missing demo units by stable ID during migration. `make down`
stops the server and preserves its data volume.
