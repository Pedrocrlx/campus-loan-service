# campus-loan-service

Loan Service for the Campus IT Loan System.

Explore the [repository map](#repository-map) or [follow a reservation request](#follow-a-reservation-request).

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

```sh
curl http://127.0.0.1:8000/health
```

Expected response: `{"status":"ok"}` with HTTP 200. This checks that the API is
running; it does not check database readiness or external dependencies.
Interactive API documentation is available at `http://127.0.0.1:8000/docs`.

`GET /device-unit/availability` lists physical units and their current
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

- `INFO` (default) logs startup, shutdown, successful reservations and waitlist
  subscriptions, and requests rejected because no unit is available (HTTP 409).
- Set `LOGGING_HANDLER_LEVEL=DEBUG` to also see each reservation and waitlist
  subscription attempt.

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

Migration `0004` adds a unique index for pending subscriptions per student and
model. Existing duplicates must be resolved before applying it.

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

## Deployment

Follow the [QA deployment checklist](docs/spec.md) to prepare
an existing environment and run the automated deployment.

The workflow runs [scripts/deploy_qa_database.sh](scripts/deploy_qa_database.sh)
in two phases under separately authenticated Azure identities.

- `bash scripts/deploy_qa_database.sh bootstrap` runs as the bootstrap identity
  before Alembic. It registers and checks the migration and runtime principals,
  then grants database and schema access.
- `bash scripts/deploy_qa_database.sh migrate` runs as the migration identity.
  It applies Alembic, checks the database revision, and grants and verifies
  runtime permissions. A failure stops deployment before the image update.

Both phases require these inputs from the deployment workflow.

- `APP` is `campus-loan-<target>`, using lowercase letters, digits and hyphens.
- `PGHOST` comes from the Terraform PostgreSQL host output and must match
  `$APP-psql.postgres.database.azure.com`.
- `PGUSER` comes from the GitHub environment variable `PGUSER` and names the
  migration PostgreSQL role.
- `BOOTSTRAP_USER` comes from `BOOTSTRAP_PGUSER` and names the bootstrap
  PostgreSQL role. It must differ from the migration and runtime roles.

The bootstrap phase also requires `TENANT` from `AZURE_TENANT_ID`,
`MIGRATION_ID` from `MIGRATION_OBJECT_ID` and `RUNTIME_ID` from the Terraform
runtime identity output. These are UUIDs, and the migration and runtime object
IDs must differ. The migrate phase requires `IMAGE` from the published workflow
image, an immutable GHCR reference with a SHA-256 digest.

The script fixes the database to `loan-data`,
uses TLS certificate verification with the Ubuntu system CA bundle, and obtains
a short-lived PostgreSQL token for each phase. See the
[QA deployment checklist](docs/spec.md) for the corresponding environment
variables and identity prerequisites. Legacy object owners must perform the
one-off cleanup before transferring ownership. Coordinate cleanup and regranting
runtime permissions to avoid an outage.

## Repository map

The service follows ports and adapters. HTTP and PostgreSQL adapters call or
implement application contracts, while domain types hold business rules. Start at
`src/main.py` for application wiring and `src/adapters/http/routes.py` for HTTP
entry points.

### HTTP and application wiring

| Path | Responsibility |
| --- | --- |
| [src/main.py](src/main.py) | Creates the FastAPI app, configures logging and the database session factory during its lifespan, registers exception handlers, and includes the router. |
| [src/adapters/http/routes.py](src/adapters/http/routes.py) | Declares HTTP paths, opens sessions, constructs repositories and use cases, and returns their results. |
| [src/adapters/http/schemas.py](src/adapters/http/schemas.py) | Defines Pydantic request validation and response shapes. |
| [src/adapters/http/exception_handlers.py](src/adapters/http/exception_handlers.py) | Converts registered application exceptions into HTTP responses. Registered once in `main.py`, handlers can be reused by any route raising the corresponding exception. |
| [src/errors.py](src/errors.py) | Names application and domain exceptions without coupling them to HTTP status codes. |
| [src/config/logging.py](src/config/logging.py) | Configures application logging. |

### Core and persistence

| Path | Responsibility |
| --- | --- |
| [src/domain/loan.py](src/domain/loan.py) | Represents a loan and validates its status, student and lifecycle timestamps. |
| [src/domain/device_unit.py](src/domain/device_unit.py) | Represents a physical device unit and its model identifier. |
| [src/domain/waitlist_subscription.py](src/domain/waitlist_subscription.py) | Represents a subscription and validates its notification status and timestamps. |
| [src/domain/timestamps.py](src/domain/timestamps.py) | Normalizes timestamps for comparisons in domain rules. |
| [src/application/ports/loan_repository.py](src/application/ports/loan_repository.py), [device_unit_repository.py](src/application/ports/device_unit_repository.py), [wait_subscription_repository.py](src/application/ports/wait_subscription_repository.py) | Contracts for reservations, inventory and waitlist persistence. |
| [src/application/use_cases/reserve_device.py](src/application/use_cases/reserve_device.py) | Reserves a unit through the loan repository. |
| [src/application/use_cases/list_device_unit_availability.py](src/application/use_cases/list_device_unit_availability.py), [count_device_model_avaiability.py](src/application/use_cases/count_device_model_avaiability.py) | List unit availability and count available units by model. |
| [src/application/use_cases/subscribe_to_waitlist.py](src/application/use_cases/subscribe_to_waitlist.py) | Checks eligibility and creates a pending waitlist subscription within a transaction. |
| [src/adapters/postgresql/models.py](src/adapters/postgresql/models.py) | SQLAlchemy table mappings, constraints and indexes. |
| [src/adapters/postgresql/loan_repository.py](src/adapters/postgresql/loan_repository.py) | Locks and reserves an eligible unit, persists the loan and translates database errors. |
| [src/adapters/postgresql/device_unit_repository.py](src/adapters/postgresql/device_unit_repository.py) | Queries unit availability and counts available units per model. |
| [src/adapters/postgresql/waitlist_repository.py](src/adapters/postgresql/waitlist_repository.py) | Runs waitlist transactions, checks pending subscriptions and persists new subscriptions. |
| [src/adapters/postgresql/engine.py](src/adapters/postgresql/engine.py) | Creates the database engine and supports Azure database authentication. |

### Tests, database and operations

| Path | Responsibility |
| --- | --- |
| [tests/test_loan_rules.py](tests/test_loan_rules.py), [test_waitlist_subscription.py](tests/test_waitlist_subscription.py) | Domain loan and waitlist rules. |
| [tests/test_device_availability.py](tests/test_device_availability.py), [test_reserve_device.py](tests/test_reserve_device.py), [test_subscribe_to_waitlist.py](tests/test_subscribe_to_waitlist.py) | Availability and application use cases. |
| [tests/test_api_responses.py](tests/test_api_responses.py), [test_reservation_database_errors.py](tests/test_reservation_database_errors.py), [test_postgresql_reservations.py](tests/test_postgresql_reservations.py) | HTTP responses, database error handling and PostgreSQL reservation behavior. |
| [migrations/env.py](migrations/env.py), [migrations/script.py.mako](migrations/script.py.mako), [alembic.ini](alembic.ini) | Alembic configuration, execution and migration template. |
| [migrations/versions/](migrations/versions/) | Schema history: initial tables (`0001`), reservation due dates (`0002`), active loan uniqueness (`0003`), and pending waitlist uniqueness (`0004`). |
| [migrations/sql/initial_inventory.sql](migrations/sql/initial_inventory.sql), [scripts/seed_local_students.sql](scripts/seed_local_students.sql) | Demo inventory and optional local student seed data. |
| [scripts/test_integration.sh](scripts/test_integration.sh) | Starts disposable PostgreSQL, applies migrations and runs database tests. |
| [pyproject.toml](pyproject.toml), [uv.lock](uv.lock), [.python-version](.python-version), [Makefile](Makefile), [.pre-commit-config.yaml](.pre-commit-config.yaml) | Python dependencies and version, repeatable commands, linting, formatting and hooks. |
| [Dockerfile](Dockerfile), [compose.yaml](compose.yaml), [.dockerignore](.dockerignore), [.gitignore](.gitignore) | Container build and local services, plus build and Git exclusions. |
| [.github/workflows/ci.yaml](.github/workflows/ci.yaml), [cd.yaml](.github/workflows/cd.yaml), [deploy-environment.yml](.github/workflows/deploy-environment.yml) | CI, image publication and reusable environment deployment. |
| [terraform/](terraform/) | Azure resource configuration, variables, provider lock file and example variable values. Terraform provisions and updates environment infrastructure during deployment. |
| [docs/mvp-definition.md](docs/mvp-definition.md), [docs/postgresql-data-model.md](docs/postgresql-data-model.md), [data-model-V.1.png](docs/data-model-V.1.png), [data-model-V.2.png](docs/data-model-V.2.png) | MVP scope, data model notes and diagrams. |

## Follow a reservation request

1. `main.py` includes the router and registers error handlers. FastAPI receives
   `POST /loan` in `routes.py`, validates the JSON body with
   `CreateReservationRequest`, and rejects invalid input with HTTP 422.
2. The route creates a PostgreSQL session and repository, then calls
   `ReserveDevice.execute(student_id, device_model_id)`. The use case depends on
   the `LoanRepository` port. The PostgreSQL adapter locks an eligible unit and
   saves the loan within a transaction.
3. On success, the route returns the domain `Loan`. FastAPI validates it against
   `LoanResponse` and returns HTTP 201. `LoanResponse` sets
   `ConfigDict(from_attributes=True)`, so Pydantic reads attributes from the
   domain object. The equivalent explicit conversion is:

   ```python
   response = LoanResponse.model_validate(loan)
   ```

4. On failure, domain or application exceptions propagate to handlers
   registered in `main.py`. For example, `DeviceUnavailableError` is handled
   by `device_unavailable_handler`, which returns HTTP 409 with
   `{"message": "No units available for this device model."}`. An existing
   active loan also returns 409, an unknown student returns 422, and a
   reservation that cannot be confirmed returns 503. These handlers are shared
   application wiring, not code that each route has to duplicate.

`GET /device-model/availability` reports available counts by model. The
`POST /waitlist` route constructs the waitlist repository and use case and
returns a `WaitlistResponse`. Eligibility errors return 404 for a model absent
from inventory and 409 for an available model or a duplicate pending
subscription. Notification delivery is not implemented by this route.
Authentication and role enforcement are also not wired into these routes.
