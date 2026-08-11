CREATE TABLE IF NOT EXISTS ddl_log (
    id SERIAL PRIMARY KEY,
    event_type TEXT,
    object_type TEXT,
    object_identity TEXT,
    logged_at TIMESTAMP DEFAULT now()
);

CREATE OR REPLACE FUNCTION log_ddl_event()
RETURNS event_trigger AS $$
DECLARE
    obj record;
BEGIN
    FOR obj IN SELECT * FROM pg_event_trigger_ddl_commands()
    LOOP
        INSERT INTO ddl_log (event_type, object_type, object_identity)
        VALUES (TG_TAG, obj.object_type, obj.object_identity);
    END LOOP;
END;
$$ LANGUAGE plpgsql;

CREATE EVENT TRIGGER dbaudit_ddl_trigger
ON ddl_command_end
EXECUTE FUNCTION log_ddl_event();

CREATE OR REPLACE FUNCTION log_ddl_drop_event()
RETURNS event_trigger AS $$
DECLARE
    obj record;
BEGIN
    FOR obj IN SELECT * FROM pg_event_trigger_dropped_objects()
        WHERE object_type IN ('table', 'view', 'index', 'sequence', 'function', 'schema')
    LOOP
        INSERT INTO ddl_log (event_type, object_type, object_identity)
        VALUES ('DROP', obj.object_type, obj.object_identity);
    END LOOP;
END;
$$ LANGUAGE plpgsql;

CREATE EVENT TRIGGER dbaudit_drop_trigger
ON sql_drop
EXECUTE FUNCTION log_ddl_drop_event();