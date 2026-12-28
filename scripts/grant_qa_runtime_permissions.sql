BEGIN;
GRANT SELECT, UPDATE (id) ON public.device_units TO :"runtime_role";
GRANT SELECT, INSERT, UPDATE (id) ON public.loans TO :"runtime_role";
GRANT SELECT, INSERT ON public.waitlist_subscriptions TO :"runtime_role";

SET LOCAL loan.runtime_role = :'runtime_role';
DO $$
DECLARE
    app_role name := current_setting('loan.runtime_role');
BEGIN
    IF NOT (
        has_database_privilege(app_role, current_database(), 'CONNECT')
        AND has_schema_privilege(app_role, 'public', 'USAGE')
        AND has_table_privilege(app_role, 'public.device_units', 'SELECT')
        AND has_column_privilege(app_role, 'public.device_units', 'id', 'UPDATE')
        AND has_table_privilege(app_role, 'public.loans', 'SELECT')
        AND has_table_privilege(app_role, 'public.loans', 'INSERT')
        AND has_column_privilege(app_role, 'public.loans', 'id', 'UPDATE')
        AND has_table_privilege(app_role, 'public.waitlist_subscriptions', 'SELECT')
        AND has_table_privilege(app_role, 'public.waitlist_subscriptions', 'INSERT')
    ) THEN
        RAISE EXCEPTION 'Missing effective permissions for the QA runtime role';
    END IF;

    IF has_schema_privilege(app_role, 'public', 'CREATE')
       OR EXISTS (
           SELECT FROM pg_class c
           WHERE c.relnamespace = 'public'::regnamespace
             AND c.relkind IN ('r', 'p', 'v', 'm', 'f')
             AND (
                 has_table_privilege(app_role, c.oid, 'UPDATE, DELETE, TRUNCATE, REFERENCES, TRIGGER, MAINTAIN')
                 OR (c.relname NOT IN ('loans', 'waitlist_subscriptions')
                     AND has_any_column_privilege(app_role, c.oid, 'INSERT'))
                 OR (c.relname NOT IN ('device_units', 'loans', 'waitlist_subscriptions')
                     AND has_any_column_privilege(app_role, c.oid, 'SELECT'))
                 OR has_any_column_privilege(app_role, c.oid, 'REFERENCES')
                 OR EXISTS (
                     SELECT FROM pg_attribute a
                     WHERE a.attrelid = c.oid AND a.attnum > 0 AND NOT a.attisdropped
                       AND (c.relname NOT IN ('device_units', 'loans') OR a.attname <> 'id')
                       AND has_column_privilege(app_role, c.oid, a.attnum, 'UPDATE')
                 )
             )
       ) OR EXISTS (
           SELECT FROM pg_class c
           WHERE c.relnamespace = 'public'::regnamespace AND CASE WHEN c.relkind = 'S'
             THEN has_sequence_privilege(app_role, c.oid, 'USAGE, SELECT, UPDATE') ELSE false END
       ) THEN
        RAISE EXCEPTION 'Unexpected privileges for the QA runtime role';
    END IF;
END $$;
COMMIT;
