# Loan Service PostgreSQL Data Model

This document defines the proposed PostgreSQL schema for the [MVP](mvp-definition.md) and the [data modelling task](https://trello.com/c/FwwHFtX4).

## Entities and relationships

Version 1 used standalone `varchar` student identifiers in loans and waitlist
subscriptions and required `due_at` at reservation time. Version 2 introduces
the `students` table: its text ID stores the Auth0 subject, its email stores
the contact address, and text foreign keys connect loans and subscriptions to
the student. Version 2 originally set the deadline at collection. Migration
`0002` requires a deadline at reservation and recalculates existing deadlines
from their reservation times.

**Version 1**

![Loan Service data model version 1](data-model-V.1.png)

**Version 2**

![Loan Service data model version 2](data-model-V.2.png)

- Each loan belongs to one student and one physical unit. A student can have multiple loans, and a unit can have multiple historical loans.
- Each waitlist subscription belongs to one student and refers to one Catalog model. It applies to any unit of that model. A student can subscribe to multiple models.
- Each physical unit belongs to one Catalog model. A Catalog model can have zero or more units and zero or more subscriptions. `device_model_id` refers to the Catalog entry's UUID, with validation across services left to the integration design. Foreign keys apply to the local `students` and `device_units` tables.

## Loan lifecycle, availability and concurrency

`loan_status` has three values. A reservation starts as `reserved`. Staff can record `reserved` → `collected` and `collected` → `returned`.

| State | Required timestamps | Timestamps that must be null | Counts as occupied |
| --- | --- | --- | --- |
| `reserved` | `reserved_at`, `due_at` | `collected_at`, `returned_at` | Yes |
| `collected` | `reserved_at`, `collected_at`, `due_at` | `returned_at` | Yes |
| `returned` | `reserved_at`, `collected_at`, `due_at`, `returned_at` | | No |

The reservation operation sets `due_at` to `reserved_at` plus 48 elapsed hours, using UTC. PostgreSQL check constraints enforce the timestamp combinations, the loan period, and chronological order. Each transition updates the loan conditional on its expected previous status.

Availability is the number of units for the requested model with no `reserved` or `collected` loan. The repository locks a candidate unit row and rechecks eligibility after acquiring the lock under `READ COMMITTED`. It then inserts the reservation in the same transaction. If the candidate has become occupied, it looks for another one. A [partial unique index](https://www.postgresql.org/docs/17/indexes-partial.html) on `loans.device_unit_id` for `reserved` and `collected` enforces at most one active loan per unit, while retaining returned loans as history. An availability read is a snapshot, and only a committed reservation confirms allocation. [PostgreSQL application-level consistency](https://www.postgresql.org/docs/17/applevel-consistency.html)

If no eligible unit remains, the reservation is rejected as unavailable. If persistence fails, the transaction rolls back and the application reports temporary unavailability.

A student may have only one `reserved` or `collected` loan per model. A second
reservation returns HTTP 409. Returned loans remain as history and permit a new
reservation; active loans for different models are allowed. The loan stores its
model ID, with a composite foreign key ensuring it matches the assigned unit.
A partial unique index on student and model enforces the rule concurrently.
Migration `0003` backfills model IDs and fails without deleting data if existing
active loans conflict. Resolve those conflicts before retrying the migration.
Deploy the migration and updated application together: older application
versions cannot insert loans after the migration.

## Student identity and notifications

`students.id` stores the validated Auth0 `sub` for the configured issuer. The Loan Service creates or refreshes the student record from the Auth0 profile when a student reserves or joins a waitlist. The authenticated request provides access to [Auth0 UserInfo](https://sus.auth0.com/docs/api/authentication/user-profile/get-user-info) with `openid` and `email` scopes. The service checks that the returned `sub` matches the validated token and uses the verified email address for `students.email`. This makes the address available when a staff member later records a collection or return. Staff accounts and permissions are managed in Auth0, and recording a collection or return needs no local staff row.

A waitlist subscription starts as `pending` with `notified_at` null. `waitlist_status` also permits `notified`, which requires a notification timestamp at or after `created_at`. A check constraint enforces those combinations. On return, the Loan Service finds all pending subscriptions for the returned unit's Catalog model and resolves the recipients through `students`. It publishes notification jobs for the Azure Function to send asynchronously. A notification grants no reservation or priority.

## Local inventory seed

Seed physical units using the exact model IDs from the Catalog seed. Each row has its own stable physical-unit UUID, even when several rows share the same model ID. Rerunning the seed inserts missing demo units by their primary key, preserving existing loan records. Inventory setup is part of seeding, and staff workflows begin with reservation collection and return.

| Catalog model ID | Catalog entry | Physical units |
| --- | --- | ---: |
| `00000000-0000-0000-0000-000000000001` | MacBook Pro M2, 16 GB / 512 GB | 3 |
| `00000000-0000-0000-0000-000000000002` | Galaxy Tab S9, 128 GB | 2 |
| `00000000-0000-0000-0000-000000000003` | MacBook Pro M2, 32 GB / 1 TB | 1 |
| `00000000-0000-0000-0000-000000000004` | Canon EOS R50 | 1 |
| `00000000-0000-0000-0000-000000000005` | Sony Alpha a6400 | 2 |
| `00000000-0000-0000-0000-000000000006` | Galaxy Tab S9, 256 GB | 1 |
| `00000000-0000-0000-0000-000000000007` | Sony WH-1000XM5 | 2 |
| `00000000-0000-0000-0000-000000000008` | Audio-Technica ATH-M50x | 1 |
| | **Total** | **13** |

The Canon EOS R50 gives the demo a single-unit model. The PostgreSQL end-to-end test should start with one free unit and submit 20 concurrent requests, then assert exactly one successful reservation and one active loan for the unit. Database fixtures can supply students for local tests. A demo of real login uses separate Auth0 accounts for staff and students.
