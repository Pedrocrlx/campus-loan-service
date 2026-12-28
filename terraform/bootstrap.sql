BEGIN;
SET LOCAL loan.role_name = :'role_name';
SET LOCAL loan.object_id = :'object_id';
SET LOCAL loan.tenant_id = :'tenant_id';

DO $$
DECLARE
    principal text := current_setting('loan.role_name');
    expected_id uuid := current_setting('loan.object_id');
    tenant uuid := current_setting('loan.tenant_id');
BEGIN
    IF NOT EXISTS (SELECT FROM pg_roles WHERE rolname::text = principal)
       AND NOT EXISTS (
           SELECT FROM pg_catalog.pgaadauth_list_principals(false)
           WHERE lower(objectid) = expected_id::text
       ) THEN
        PERFORM pg_catalog.pgaadauth_create_principal_with_oid(
            principal, expected_id::text, 'service', false, false
        );
    END IF;

    IF NOT EXISTS (
        SELECT FROM pg_catalog.pgaadauth_list_principals(false)
        WHERE rolename::text = principal AND lower(objectid) = expected_id::text
          AND lower(tenantid) = tenant::text AND lower(principaltype) = 'service'
          AND isadmin = 0
    ) THEN
        RAISE EXCEPTION 'Existing PostgreSQL principal has a different Entra object ID';
    END IF;
END $$;
COMMIT;
