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
uv run --locked alembic current --check-heads
docker cp scripts/cleanup_legacy_qa_privileges.sql "$container:/tmp/"
docker cp scripts/grant_qa_runtime_permissions.sql "$container:/tmp/"

qa_psql() {
    docker exec -i "$container" psql -X -U postgres -v ON_ERROR_STOP=1 \
        -v runtime_role=campus-loan-qa-identity "$@"
}

expect_grant_failure() {
    expected_error=$1
    shift
    if output=$(qa_psql "$@" -f /tmp/grant_qa_runtime_permissions.sql 2>&1); then
        echo "Expected grant failure: $expected_error" >&2
        exit 1
    fi
    printf '%s\n' "$output" | grep -F "$expected_error"
}

expect_runtime_denial() {
    if output=$(qa_psql -v VERBOSITY=verbose -c 'SET ROLE "campus-loan-qa-identity"' -c "$1" 2>&1); then
        echo "Unexpected access for the QA runtime role: $1" >&2
        exit 1
    fi
    printf '%s\n' "$output" | grep -F '42501'
}

bootstrap_identity() {
    qa_psql -v role_name=campus-loan-qa-identity -v object_id="$1" \
        -v tenant_id=aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaaa < terraform/bootstrap.sql
}

# Stand in for Azure's Entra extension on the disposable PostgreSQL server.
qa_psql <<'SQL'
CREATE SCHEMA stub;
CREATE TABLE stub.test_principals (
    rolename name PRIMARY KEY, principaltype text, objectid text, tenantid text, ismfa int, isadmin int
);
CREATE FUNCTION pg_catalog.pgaadauth_list_principals(boolean)
RETURNS SETOF stub.test_principals LANGUAGE sql AS 'SELECT * FROM stub.test_principals';
CREATE FUNCTION pg_catalog.pgaadauth_create_principal_with_oid(text, text, text, boolean, boolean)
RETURNS text LANGUAGE plpgsql AS $$
BEGIN
    EXECUTE format('CREATE ROLE %I LOGIN', $1);
    INSERT INTO stub.test_principals VALUES ($1, $3, $2, 'aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaaa', $5::int, $4::int);
    RETURN $1;
END $$;
SQL
bootstrap_identity 11111111-1111-1111-1111-111111111111
bootstrap_identity 11111111-1111-1111-1111-111111111111
if output=$(bootstrap_identity 22222222-2222-2222-2222-222222222222 2>&1); then
    echo 'Expected bootstrap to reject an Entra object ID mismatch' >&2
    exit 1
fi
printf '%s\n' "$output" | grep -F 'Existing PostgreSQL principal has a different Entra object ID'

expect_grant_failure 'Missing effective permissions for the QA runtime role' \
    -c 'GRANT SELECT ON ALL TABLES IN SCHEMA public TO "campus-loan-qa-identity"' \
    -c 'SET ROLE "campus-loan-qa-identity"'
qa_psql -f /tmp/cleanup_legacy_qa_privileges.sql

check_runtime_permissions() {
    qa_psql -f /tmp/grant_qa_runtime_permissions.sql
    qa_psql <<'SQL'
SET ROLE "campus-loan-qa-identity";
SELECT * FROM public.device_units LIMIT 1 FOR UPDATE;
SELECT id FROM public.loans LIMIT 1 FOR SHARE;
DO $$
BEGIN
    IF NOT has_column_privilege('public.device_units', 'id', 'UPDATE')
       OR NOT has_table_privilege('public.loans', 'INSERT')
       OR NOT has_table_privilege('public.waitlist_subscriptions', 'INSERT')
       OR has_table_privilege('public.alembic_version', 'SELECT, INSERT, UPDATE, DELETE, TRUNCATE, REFERENCES, TRIGGER, MAINTAIN')
       OR has_table_privilege('public.students', 'DELETE')
       OR has_table_privilege('public.device_units', 'DELETE')
       OR has_table_privilege('public.loans', 'DELETE')
       OR has_table_privilege('public.waitlist_subscriptions', 'DELETE') THEN
        RAISE EXCEPTION 'Unexpected privileges for the QA runtime role';
    END IF;
END $$;
SQL
    expect_runtime_denial 'DELETE FROM public.loans WHERE false'
    expect_runtime_denial 'SELECT * FROM public.alembic_version'
}

check_runtime_permissions
qa_psql <<'SQL'
CREATE SEQUENCE public.legacy_sequence;
GRANT SELECT, INSERT, UPDATE, DELETE ON ALL TABLES IN SCHEMA public TO :"runtime_role";
GRANT USAGE, SELECT ON ALL SEQUENCES IN SCHEMA public TO :"runtime_role";
ALTER DEFAULT PRIVILEGES IN SCHEMA public GRANT SELECT, INSERT, UPDATE, DELETE ON TABLES TO :"runtime_role";
ALTER DEFAULT PRIVILEGES IN SCHEMA public GRANT USAGE, SELECT ON SEQUENCES TO :"runtime_role";
SQL
expect_grant_failure 'Unexpected privileges for the QA runtime role'
qa_psql -f /tmp/cleanup_legacy_qa_privileges.sql
check_runtime_permissions
qa_psql <<'SQL'
CREATE TABLE public.future_table (id integer);
CREATE SEQUENCE public.future_sequence;
SET ROLE "campus-loan-qa-identity";
DO $$
BEGIN
    IF has_sequence_privilege('public.legacy_sequence', 'SELECT, USAGE')
       OR has_sequence_privilege('public.future_sequence', 'SELECT, USAGE')
       OR has_table_privilege('public.future_table', 'SELECT, INSERT, UPDATE, DELETE')
       OR has_table_privilege('public.students', 'SELECT, INSERT, UPDATE')
       OR has_table_privilege('public.device_units', 'INSERT, UPDATE')
       OR has_table_privilege('public.loans', 'UPDATE')
       OR has_table_privilege('public.waitlist_subscriptions', 'UPDATE') THEN
        RAISE EXCEPTION 'Unexpected privileges for the QA runtime role';
    END IF;
END $$;
SQL

qa_psql -c 'CREATE ROLE legacy_writer' -c 'GRANT legacy_writer TO "campus-loan-qa-identity"'
for role in legacy_writer PUBLIC; do
    qa_psql -c "GRANT DELETE ON public.loans TO $role"
    expect_grant_failure 'Unexpected privileges for the QA runtime role'
    qa_psql -c "REVOKE DELETE ON public.loans FROM $role"
    qa_psql -c "GRANT SELECT ON public.alembic_version TO $role"
    expect_grant_failure 'Unexpected privileges for the QA runtime role'
    qa_psql -c "REVOKE SELECT ON public.alembic_version FROM $role"
done
check_runtime_permissions

uv run --locked pytest tests/test_postgresql_reservations.py -v --cov=src --cov-report=term-missing "$@"
