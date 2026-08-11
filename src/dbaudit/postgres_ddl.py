def get_recent_ddl_events(conn, since_id=0):
    """
    Returnează evenimentele DDL noi din ddl_log, cu id mai mare decât
    'since_id' (ultimul pe care l-am mai citit deja).
    """
    cur = conn.cursor()
    cur.execute("""
        SELECT id, event_type, object_type, object_identity, logged_at
        FROM ddl_log
        WHERE id > %s
        ORDER BY id ASC;
    """, (since_id,))

    columns = ["id", "event_type", "object_type", "object_identity", "logged_at"]
    events = []
    for row in cur.fetchall():
        events.append(dict(zip(columns, row)))

    cur.close()
    return events