import time
import psycopg2
from rich.console import Console

from src.dbaudit.postgres_cdc import create_replication_slot, read_changes, drop_replication_slot
from src.dbaudit.postgres_ddl import get_recent_ddl_events


console = Console()


def watch_postgres(dsn, interval=2):
    """
    Ascultă continuu schimbările din PostgreSQL — atât date (INSERT/UPDATE/DELETE)
    cât și structură (CREATE/ALTER/DROP) — verificând la fiecare `interval` secunde.
    Rulează până la Ctrl+C.
    """
    conn = psycopg2.connect(dsn)
    conn.autocommit = True

    create_replication_slot(conn)
    last_ddl_id = 0

    console.print("[green]Ascult schimbări live (date + structură)... (Ctrl+C pentru oprire)[/green]")

    try:
        while True:
            # Date (INSERT/UPDATE/DELETE)
            events = read_changes(conn)
            for e in events:
                kind = e["kind"]
                color = {"INSERT": "green", "UPDATE": "yellow", "DELETE": "red"}.get(kind, "white")
                console.print(f"[{color}]{kind}[/{color}] pe {e['table']}: {e['columns']}")

            # Structură (CREATE/ALTER/DROP)
            ddl_events = get_recent_ddl_events(conn, since_id=last_ddl_id)
            for d in ddl_events:
                console.print(f"[bold magenta]{d['event_type']}[/bold magenta] pe {d['object_type']} {d['object_identity']}")
                last_ddl_id = d["id"]

            time.sleep(interval)
    except KeyboardInterrupt:
        console.print("\n[cyan]Opresc și curăț replication slot-ul...[/cyan]")
    finally:
        drop_replication_slot(conn)
        conn.close()