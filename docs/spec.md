# QA deployment checklist

**Historical:** superseded for the first QA deployment phase by the [first QA deployment runbook](first-qa-deployment.md).

Checked items exist in the workflow. Deployment and acceptance remain unverified.
On 28 December 2026, `/health` returned 200 and availability returned 13 records.
See [QA evidence](https://app.notion.com/p/444f0fdef6b981b6867bcfd79590be24).

1. [x] The workflow contains OIDC login, Terraform plan and apply, principal
   registration, migration, grants, image update and QA reservation checks.
2. [ ] Prepare existing QA with PostgreSQL 17, database `loan-data`, a Container
   App and a PostgreSQL Entra administrator. Prepare a trusted ephemeral Ubuntu
   runner labelled `loan-qa` with Docker, jq, psql, Azure CLI and uv able to
   supply Python 3.14. Verify access to GitHub, GHCR and Azure.
3. [ ] Record fixed runner and app egress IPv4 addresses. Replace the broad
   `AllowAzureServices` firewall rule with the approved allowlist and verify
   connectivity.
4. [ ] Create the Azure Storage `tfstate` container. Securely back up existing
   local Terraform state, which may contain secrets. Migrate it with
   `terraform init -migrate-state`, setting `storage_account_name` and key
   `loan-qa.tfstate`. Verify the listing and review a plan with actual QA values.
   The Container App and PostgreSQL Entra administrator must remain unchanged.
   Never publish state or plans.
5. [ ] Create `qa` under repository **Settings → Environments → qa** and restrict
   deployment branches. Configure these environment variables from Azure or the
   relevant administrators:

   | Variable | Value |
   | --- | --- |
   | `AZURE_CLIENT_ID`, `AZURE_TENANT_ID`, `AZURE_SUBSCRIPTION_ID` | Deployment application client ID, tenant ID and subscription ID. |
   | `TF_STATE_ACCOUNT` | Storage account containing the `tfstate` container. |
   | `CONTAINER_APPS_LOCATION`, `POSTGRESQL_LOCATION` | Existing resource regions. |
   | `POSTGRESQL_ENTRA_ADMIN_NAME`, `POSTGRESQL_ENTRA_ADMIN_OBJECT_ID`, `POSTGRESQL_ENTRA_ADMIN_TYPE` | Existing PostgreSQL Entra administrator name, object ID and type (`User`, `Group` or `ServicePrincipal`). |
   | `POSTGRESQL_ADMIN_LOGIN` | Existing PostgreSQL administrator login. |
   | `POSTGRESQL_ALLOWED_IPS` | JSON map of fixed public IPv4 addresses with `runner` and `app` keys and named entries for additional approved egress addresses. |
   | `BOOTSTRAP_CLIENT_ID`, `BOOTSTRAP_PGUSER` | Preauthorized Entra administrator application client ID and PostgreSQL role name. |
   | `MIGRATION_CLIENT_ID`, `MIGRATION_OBJECT_ID`, `PGUSER` | Migration application client ID, service principal object ID and display name. `PGUSER` must match that display name and differ from bootstrap and runtime roles. Use the service principal object ID, not the app registration object ID. |
6. [ ] Set `POSTGRESQL_ADMIN_PASSWORD` as a `qa` environment secret using the
   existing administrator password. Current Terraform enables password
   authentication and requires it to manage the server. Keep credentials out
   of the repository and logs.
7. [x] GitHub supplies `GITHUB_TOKEN` automatically. The workflow obtains
   short-lived Entra tokens automatically as `PGPASSWORD` for bootstrap and
   migration. Terraform supplies the Container App `AZURE_CLIENT_ID` for its
   managed identity and `PGUSER` for its PostgreSQL role, plus connection
   settings `PGHOST`, `PGDATABASE`, `PGPORT` and `PGSSLMODE`. The app uses a
   short-lived Entra token as its database password.
   Its `AZURE_CLIENT_ID` and `PGUSER` differ from the GitHub environment values.
8. [ ] Federate the deployment, bootstrap and migration applications with subject
   `repo:<owner>/<repository>:environment:qa`. Give the deployment identity
   state access and Microsoft Graph read access for principal verification.
   Bootstrap must already be a PostgreSQL Entra administrator authorized to
   grant database and schema privileges.
9. [x] Review `terraform/bootstrap.sql`,
   `scripts/cleanup_legacy_qa_privileges.sql`,
   `scripts/grant_qa_runtime_permissions.sql` and the inline workflow commands.
   Legacy cleanup is a one-off prerequisite, not part of the recurring grant script.
10. [x] Add a pipeline `.sh` script to orchestrate existing SQL with explicit
    non-secret inputs, TLS verification, short-lived tokens and fail-fast,
    idempotent behavior. Run principal registration and database/schema grants
    as the bootstrap identity before Alembic. After Alembic, run runtime grants
    as the migration owner and verify effective privileges, including denial of
    DELETE and migration metadata access. Keep owner-led cleanup as a one-off
    prerequisite where automation lacks authority. Do not log tokens.
11. [x] Document the script in `README.md`, including its purpose, inputs and
    pipeline phases before and after Alembic.
12. [ ] The corresponding inline workflow commands use the script. Local checks
    cover the orchestration. Live deployment verification remains pending.
    Verify fresh and legacy schemas, repeated runs, principal mismatches,
    inherited and PUBLIC privileges, migration head and failures. Confirm a
    failure blocks the image update.
13. [ ] Run the script's bootstrap phase once to register principals before
    preparing existing database ownership. Connect over TLS using short-lived
    Entra tokens without logging them. Each original creator must review and
    remove legacy direct grants and creator-specific defaults before ownership
    transfers. Coordinate cleanup and runtime regrant to avoid an outage. Inspect
    inherited and PUBLIC access separately. Transfer migration-managed tables
    including `alembic_version`, sequences and enum types to the migration role
    without losing data. Verify the migration role can own and alter these objects.
14. [ ] Verify the actual database revision and compatibility. QA was recorded at
    revision `0004`. Confirm the plan preserves the Entra administrator and OIDC
    login works. Run deployment twice to verify registration, migrations and grants.
    An image update failure does not roll back migrations, so check compatibility
    before rollback.
15. [ ] Verify health and availability and inspect the `qa-reservations`
    artifact. Unknown-student rollback and the 20-request last-unit race must
    pass without skips, with exactly one reservation and consistent state. Verify
    backend roles, staff-only operations, 403 responses, the BFF connection, and
    retry and failure behavior. Report blocked checks.
16. [ ] Separately eliminate `POSTGRESQL_ADMIN_PASSWORD`. First validate Entra
    administrator access and review a safe Terraform plan. Then change server
    authentication to Entra-only and remove password inputs and workflow checks. Verify
    migration, runtime access and deployment before removing the GitHub secret.
17. [ ] Before enabling staging and production, prepare separate resources, state
    keys, identities, configuration, secrets and GitHub environment reviewers.
    Validate backend authorization, Azure RBAC and network access. Set
    `ENABLE_PROMOTION=true` as a GitHub **repository variable** only after these
    checks pass. The calling CD workflow reads it before selecting an environment.
