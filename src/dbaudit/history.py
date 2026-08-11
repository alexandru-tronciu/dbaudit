import sqlite3
from pathlib import Path


DB_PATH = Path("dbaudit_history.sqlite")


def init_history_db():
    """
    Creează baza de date SQLite locală și tabelul de istoric, dacă nu există deja.
    """
    conn = sqlite3.connect(DB_PATH)
    conn.execute("""
        CREATE TABLE IF NOT EXISTS history (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            engine TEXT NOT NULL,
            query_type TEXT NOT NULL,
            table_name TEXT,
            query_text TEXT,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        );
    """)
    conn.commit()
    return conn


def save_event(conn, engine, query_type, table_name, query_text):
    """
    Salvează un eveniment detectat (schimbare de date sau structură) în istoric.
    """
    conn.execute("""
        INSERT INTO history (engine, query_type, table_name, query_text)
        VALUES (?, ?, ?, ?);
    """, (engine, query_type, table_name, query_text))
    conn.commit()