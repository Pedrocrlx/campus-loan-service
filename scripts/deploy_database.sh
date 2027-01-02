#!/usr/bin/env bash
set +x
set -euo pipefail

cd "$(dirname "${BASH_SOURCE[0]}")/.."
export PGDATABASE=loan-data PGSSLMODE=verify-full PGCONNECT_TIMEOUT=20
export PGSSLROOTCERT=/etc/ssl/certs/ca-certificates.crt
unset PGSERVICE PGHOSTADDR PGOPTIONS
export PGPORT=5432

validate_inputs() {
    : "${APP:?}" "${PGHOST:?}" "${PGUSER:?}" "${BOOTSTRAP_USER:?}"
    if [[ $# != 1 || ( $1 != bootstrap && $1 != migrate ) ]]; then
        echo "Unsupported phase: ${1:-}" >&2
        exit 2
    fi
    if [[ ! $APP =~ ^campus-loan-[a-z0-9-]+$ || $PGHOST != "$APP-psql.postgres.database.azure.com" ]]; then
        echo "PGHOST must match the PostgreSQL host for APP" >&2
        exit 2
    fi
    if [[ $PGUSER == "$BOOTSTRAP_USER" || $PGUSER == "$runtime" || $BOOTSTRAP_USER == "$runtime" ]]; then
        echo "Database roles must differ" >&2
        exit 2
    fi
    if [[ $1 == bootstrap ]]; then
        : "${TENANT:?}" "${MIGRATION_ID:?}" "${RUNTIME_ID:?}"
        local uuid='^[[:xdigit:]]{8}(-[[:xdigit:]]{4}){3}-[[:xdigit:]]{12}$'
        if [[ ! $TENANT =~ $uuid || ! $MIGRATION_ID =~ $uuid || ! $RUNTIME_ID =~ $uuid ]]; then
            echo "TENANT, MIGRATION_ID, and RUNTIME_ID must be valid UUIDs" >&2
            exit 2
        fi
        if (shopt -s nocasematch && [[ $MIGRATION_ID == "$RUNTIME_ID" ]]); then
            echo "Database principal IDs must differ" >&2
            exit 2
        fi
    elif [[ ! ${IMAGE:-} =~ ^ghcr\.io/[a-z0-9._/-]+@sha256:[a-f0-9]{64}$ ]]; then
        echo "IMAGE must be an immutable GHCR image reference with a SHA-256 digest" >&2
        exit 2
    fi
}

acquire_database_token() {
    PGPASSWORD=$(az account get-access-token --resource-type oss-rdbms --query accessToken -o tsv)
    : "${PGPASSWORD:?Database token acquisition failed}"
    export PGPASSWORD
}

bootstrap_database() {
    local admin=(psql -X -w -v ON_ERROR_STOP=1 -U "$BOOTSTRAP_USER")
    "${admin[@]}" -d postgres -v tenant_id="$TENANT" \
        -v role_name="$PGUSER" -v object_id="$MIGRATION_ID" -f terraform/bootstrap.sql
    "${admin[@]}" -d postgres -v tenant_id="$TENANT" \
        -v role_name="$runtime" -v object_id="$RUNTIME_ID" -f terraform/bootstrap.sql
    "${admin[@]}" -v owner="$PGUSER" -v runtime="$runtime" <<'SQL'
BEGIN;
GRANT CONNECT ON DATABASE "loan-data" TO :"owner", :"runtime";
GRANT USAGE, CREATE ON SCHEMA public TO :"owner";
GRANT USAGE ON SCHEMA public TO :"runtime";
COMMIT;
SQL
}

migrate_database() {
    docker run --rm -e DATABASE_URL=postgresql+psycopg:// \
        -e PGHOST -e PGDATABASE -e PGUSER -e PGPASSWORD \
        -e PGSSLMODE -e PGSSLROOTCERT -e PGCONNECT_TIMEOUT \
        "$IMAGE" sh -ec 'alembic upgrade head && alembic current --check-heads'
    psql -X -w -v ON_ERROR_STOP=1 -v runtime_role="$runtime" \
        -f scripts/grant_qa_runtime_permissions.sql
}

runtime="${APP:?}-identity"
validate_inputs "$@"
acquire_database_token
if [[ $1 == bootstrap ]]; then
    bootstrap_database
else
    migrate_database
fi
