"""Exercise the QA database deployment CLI with isolated external commands."""

import subprocess
from pathlib import Path

import pytest

DATABASE_TOKEN = "test-database-token"
IMAGE_DIGEST = "ghcr.io/owner/repo@sha256:" + "a" * 64


@pytest.fixture
def deployment(tmp_path: Path) -> dict[str, str]:
    """Create an isolated deployment environment with fake CLI tools.

    Args:
        tmp_path: Private directory for executables and command history.

    Returns:
        Environment supplied to the deployment process.
    """
    for command in ("az", "psql", "docker"):
        executable = tmp_path / command
        executable.write_text(
            f"""#!/bin/sh
set -eu
command=${{0##*/}}
echo "$command $*" >> "$COMMAND_LOG"
if [ "$command" = "${{FAIL_COMMAND:-}}" ]; then
    exit 42
fi
if [ "$command" = az ]; then
    echo {DATABASE_TOKEN}
    exit 0
fi
test "$PGPASSWORD" = {DATABASE_TOKEN}
test "$PGHOST" = campus-loan-qa-psql.postgres.database.azure.com
test "$PGDATABASE" = loan-data
test "$PGSSLMODE" = verify-full
test "$PGSSLROOTCERT" = /etc/ssl/certs/ca-certificates.crt
test "$PGCONNECT_TIMEOUT" = 20
if [ "$command" = psql ]; then
    echo "user=$PGUSER" >> "$COMMAND_LOG"
    cat >> "$COMMAND_LOG"
fi
"""
        )
        executable.chmod(0o700)
    return {
        "PATH": f"{tmp_path}:/usr/bin:/bin",
        "COMMAND_LOG": str(tmp_path / "commands"),
        "APP": "campus-loan-qa",
        "PGHOST": "campus-loan-qa-psql.postgres.database.azure.com",
        "PGUSER": "loan-migration",
        "BOOTSTRAP_USER": "loan-bootstrap",
        "TENANT": "aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaaa",
        "MIGRATION_ID": "11111111-1111-1111-1111-111111111111",
        "RUNTIME_ID": "22222222-2222-2222-2222-222222222222",
    }


def run_deployment(
    phase: str, environment: dict[str, str]
) -> tuple[subprocess.CompletedProcess[str], str]:
    """Run a deployment phase with the provided environment.

    Args:
        phase: Database deployment phase.
        environment: Explicit inputs and fake CLI settings.

    Returns:
        Process result and commands observed at external boundaries.
    """
    result = subprocess.run(
        ["bash", "scripts/deploy_qa_database.sh", phase],
        env=environment,
        stdin=subprocess.DEVNULL,
        capture_output=True,
        text=True,
        timeout=5,
    )
    command_log = Path(environment["COMMAND_LOG"])
    commands = command_log.read_text() if command_log.exists() else ""
    assert DATABASE_TOKEN not in result.stdout + result.stderr + commands
    return result, commands


def test_bootstrap_registers_principals_and_grants_access(
    deployment: dict[str, str],
) -> None:
    """Verify that the administrator registers both roles and grants access.

    Args:
        deployment: Isolated runner environment.
    """
    result, commands = run_deployment("bootstrap", deployment)

    assert result.returncode == 0, result.stderr
    assert "az account get-access-token" in commands and "oss-rdbms" in commands
    assert commands.count("terraform/bootstrap.sql") == 2
    for role, key in (
        ("loan-migration", "MIGRATION_ID"),
        ("campus-loan-qa-identity", "RUNTIME_ID"),
    ):
        registration = next(
            line for line in commands.splitlines() if f"role_name={role}" in line
        )
        assert f"object_id={deployment[key]}" in registration
        assert f"tenant_id={deployment['TENANT']}" in registration
    for line in commands.splitlines():
        if line.startswith("psql "):
            assert "-U loan-bootstrap" in line and "ON_ERROR_STOP=1" in line
    assert 'GRANT CONNECT ON DATABASE "loan-data"' in commands
    assert "GRANT USAGE, CREATE ON SCHEMA public" in commands
    assert "GRANT USAGE ON SCHEMA public" in commands
    assert "docker" not in commands
    assert "cleanup_legacy" not in commands


def test_migrate_applies_migrations_and_verifies_runtime_privileges(
    deployment: dict[str, str],
) -> None:
    """Verify that the owner checks the migration head before runtime grants.

    Args:
        deployment: Isolated runner environment.
    """
    result, commands = run_deployment("migrate", deployment | {"IMAGE": IMAGE_DIGEST})

    assert result.returncode == 0, result.stderr
    migration, grants = commands.split("scripts/grant_qa_runtime_permissions.sql")
    assert "docker run" in migration and IMAGE_DIGEST in migration
    assert migration.index("alembic upgrade head") < migration.index(
        "alembic current --check-heads"
    )
    settings = (
        "PGHOST PGUSER PGDATABASE PGPASSWORD PGSSLMODE PGSSLROOTCERT PGCONNECT_TIMEOUT"
    )
    for setting in settings.split():
        assert f"-e {setting} " in migration
    assert "runtime_role=campus-loan-qa-identity" in migration
    assert "ON_ERROR_STOP=1" in migration
    assert "user=loan-migration" in grants
    assert "terraform/bootstrap.sql" not in commands
    assert "cleanup_legacy" not in commands


@pytest.mark.parametrize(
    ("phase", "key"),
    [
        ("bootstrap", key)
        for key in (
            "APP",
            "PGHOST",
            "PGUSER",
            "BOOTSTRAP_USER",
            "TENANT",
            "MIGRATION_ID",
            "RUNTIME_ID",
        )
    ]
    + [("migrate", "IMAGE")],
)
def test_rejects_missing_inputs(
    deployment: dict[str, str], phase: str, key: str
) -> None:
    """Verify that missing inputs stop deployment before authentication.

    Args:
        deployment: Isolated runner environment.
        phase: Database deployment phase.
        key: Required input to omit.
    """
    deployment.pop(key, None)
    result, commands = run_deployment(phase, deployment)

    assert result.returncode != 0
    assert not commands


@pytest.mark.parametrize(
    ("phase", "key", "value"),
    [
        ("bootstrap", "TENANT", "invalid"),
        ("bootstrap", "MIGRATION_ID", "invalid"),
        ("bootstrap", "RUNTIME_ID", "11111111-1111-1111-1111-111111111111"),
        ("bootstrap", "PGUSER", "loan-bootstrap"),
        ("bootstrap", "PGUSER", "campus-loan-qa-identity"),
        ("migrate", "PGHOST", "external.example.com"),
        ("migrate", "IMAGE", "ghcr.io/owner/repo:latest"),
    ],
)
def test_rejects_invalid_inputs(
    deployment: dict[str, str], phase: str, key: str, value: str
) -> None:
    """Verify that invalid inputs stop deployment before authentication.

    Args:
        deployment: Isolated runner environment.
        phase: Database deployment phase.
        key: Input to override.
        value: Invalid input.
    """
    result, commands = run_deployment(
        phase, deployment | {"IMAGE": IMAGE_DIGEST, key: value}
    )

    assert result.returncode != 0
    assert not commands


@pytest.mark.parametrize(
    ("phase", "command", "blocked"),
    [
        ("bootstrap", "az", "psql"),
        ("bootstrap", "psql", "GRANT CONNECT"),
        ("migrate", "docker", "psql"),
        ("migrate", "psql", None),
    ],
)
def test_stops_on_command_failure(
    deployment: dict[str, str], phase: str, command: str, blocked: str | None
) -> None:
    """Verify that a failed command blocks subsequent deployment steps.

    Args:
        deployment: Isolated runner environment.
        phase: Database deployment phase.
        command: External command that fails.
        blocked: Operation that must not run.
    """
    result, commands = run_deployment(
        phase, deployment | {"IMAGE": IMAGE_DIGEST, "FAIL_COMMAND": command}
    )

    assert result.returncode != 0
    assert commands.count(f"{command} ") == 1
    if blocked is not None:
        assert blocked not in commands
