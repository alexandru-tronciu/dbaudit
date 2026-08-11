import psycopg2
import re


def create_replication_slot(conn, slot_name="dbaudit_slot"):
    """
    Creează un replication slot temporar, folosind plugin-ul test_decoding,
    inclus implicit în orice instalare standard de PostgreSQL.
    """
    cur = conn.cursor()
    cur.execute("""
        SELECT pg_create_logical_replication_slot(%s, 'test_decoding')
        WHERE NOT EXISTS (
            SELECT 1 FROM pg_replication_slots WHERE slot_name = %s
        );
    """, (slot_name, slot_name))
    conn.commit()
    cur.close()


def read_changes(conn, slot_name="dbaudit_slot"):
    """
    Citește schimbările acumulate în slot, de la ultima citire.
    test_decoding returnează text simplu, nu JSON, deci parsăm manual
    liniile relevante (BEGIN/COMMIT sunt ignorate, ne interesează
    doar INSERT/UPDATE/DELETE).
    """
    cur = conn.cursor()
    cur.execute("""
        SELECT data FROM pg_logical_slot_get_changes(%s, NULL, NULL);
    """, (slot_name,))

    events = []
    pattern = re.compile(r"table (\S+): (INSERT|UPDATE|DELETE): (.*)")

    for (line,) in cur.fetchall():
        match = pattern.match(line)
        if match:
            table, kind, columns = match.groups()
            events.append({
                "table": table,
                "kind": kind,
                "columns": columns
            })

    cur.close()
    return events


def drop_replication_slot(conn, slot_name="dbaudit_slot"):
    """
    Șterge slot-ul — important, altfel rămâne 'orfan' și poate bloca
    curățarea WAL-ului pe server.
    """
    cur = conn.cursor()
    cur.execute("SELECT pg_drop_replication_slot(%s);", (slot_name,))
    conn.commit()
    cur.close()