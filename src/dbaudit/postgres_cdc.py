import psycopg2
import json


def create_replication_slot(conn, slot_name="dbaudit_slot"):
    """
    Creează un replication slot temporar, folosind plugin-ul wal2json,
    care traduce automat schimbările din WAL în format JSON, ușor de citit.
    """
    cur = conn.cursor()
    cur.execute("""
        SELECT pg_create_logical_replication_slot(%s, 'wal2json')
        WHERE NOT EXISTS (
            SELECT 1 FROM pg_replication_slots WHERE slot_name = %s
        );
    """, (slot_name, slot_name))
    conn.commit()
    cur.close()


def read_changes(conn, slot_name="dbaudit_slot"):
    """
    Citește schimbările acumulate în slot, de la ultima citire.
    Returnează o listă de evenimente (INSERT/UPDATE/DELETE), decodate din JSON.
    """
    cur = conn.cursor()
    cur.execute("""
        SELECT data FROM pg_logical_slot_get_changes(%s, NULL, NULL);
    """, (slot_name,))

    events = []
    for (raw_json,) in cur.fetchall():
        parsed = json.loads(raw_json)
        for change in parsed.get("change", []):
            events.append(change)

    cur.close()
    return events


def drop_replication_slot(conn, slot_name="dbaudit_slot"):
    """
    Șterge slot-ul — important, altfel rămâne 'orfan' și poate bloca
    curățarea WAL-ului pe server (exact grija menționată la tabletail al lui Dan).
    """
    cur = conn.cursor()
    cur.execute("SELECT pg_drop_replication_slot(%s);", (slot_name,))
    conn.commit()
    cur.close()