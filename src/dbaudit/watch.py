import time
import psycopg2
from rich.console import Console
from datetime import datetime

from src.dbaudit.postgres_cdc import create_replication_slot, read_changes, drop_replication_slot
from src.dbaudit.postgres_ddl import get_recent_ddl_events
from src.dbaudit.history import init_history_db, save_event

console = Console()

HISTORY_DSN = "postgresql://dbaudit:dbaudit@localhost:5434/dbaudit_demo"


def watch_postgres(dsn, interval=2):
    conn = psycopg2.connect(dsn)
    conn.autocommit = True
    create_replication_slot(conn)
    last_ddl_id = 0

    history_conn = init_history_db(HISTORY_DSN)

    console.print("[green]Ascult schimbări live (date + structură)... (Ctrl+C pentru oprire)[/green]")
    try:
        while True:
            events = read_changes(conn)
            for e in events:
                if "audit_history" in e["table"] or "ddl_log" in e["table"]:
                    continue  # evităm auto-referențierea infinită
                kind = e["kind"]
                color = {"INSERT": "green", "UPDATE": "yellow", "DELETE": "red"}.get(kind, "white")
                console.print(f"[{color}]{kind}[/{color}] pe {e['table']}: {e['columns']}")
                save_event(history_conn, "postgres", kind, e["table"], e["columns"])

            ddl_events = get_recent_ddl_events(conn, since_id=last_ddl_id)
            for d in ddl_events:
                console.print(f"[bold magenta]{d['event_type']}[/bold magenta] pe {d['object_type']} {d['object_identity']}")
                save_event(history_conn, "postgres", d["event_type"], d["object_identity"], d["event_type"])
                last_ddl_id = d["id"]

            time.sleep(interval)
    except KeyboardInterrupt:
        print("\nOpresc ascultarea (slot-ul rămâne activ, evenimentele viitoare se acumulează)...")
    finally:
        # Slot-ul NU se șterge — persistă între rulări, ca la un CDC real,
        # ca să nu pierdem evenimente cât timp watcher-ul e oprit.
        conn.close()
        history_conn.close()


def watch_clickhouse(host, port, username, password, interval=2):
    import clickhouse_connect
    from src.dbaudit.clickhouse_watch import get_recent_events

    client = clickhouse_connect.get_client(host=host, port=port, username=username, password=password)
    history_conn = init_history_db(HISTORY_DSN)

    seen_ids = set()
    console.print("[green]Ascult schimbări live ClickHouse (date + structură)... (Ctrl+C pentru oprire)[/green]")

    try:
        while True:
            events = get_recent_events(client, seen_ids)
            for e in events:
                kind = e["query_kind"]
                color = {"Insert": "green", "Create": "magenta", "Alter": "magenta", "Drop": "magenta"}.get(kind, "white")
                console.print(f"[{color}]{kind}[/{color}] pe {e['tables']}: {e['query'][:80]}")
                table_name = e["tables"][0] if e["tables"] else None
                save_event(history_conn, "clickhouse", kind, table_name, e["query"])
            time.sleep(interval)
    except KeyboardInterrupt:
        console.print("\n[cyan]Opresc ascultarea ClickHouse...[/cyan]")
    finally:
        history_conn.close()