import psycopg2


def init_history_db(dsn):
    """
    Deschide o conexiune la PostgreSQL, dedicată scrierii în audit_history.
    """
    conn = psycopg2.connect(dsn)
    conn.autocommit = True
    cur = conn.cursor()
    cur.execute("""
        CREATE TABLE IF NOT EXISTS audit_history (
            id SERIAL PRIMARY KEY,
            engine TEXT NOT NULL,
            query_type TEXT NOT NULL,
            table_name TEXT,
            query_text TEXT,
            created_at TIMESTAMP DEFAULT now()
        );
    """)
    cur.close()
    return conn


def save_event(conn, engine, query_type, table_name, query_text):
    """
    Salvează un eveniment detectat (schimbare de date sau structură),
    indiferent de pe ce motor vine, în tabelul central audit_history.
    """
    try:
        cur = conn.cursor()
        cur.execute("""
            INSERT INTO audit_history (engine, query_type, table_name, query_text)
            VALUES (%s, %s, %s, %s);
        """, (engine, query_type, table_name, query_text))
        cur.close()
    except Exception as ex:
        print(f"[EROARE la salvarea în audit_history]: {ex}")