from unittest.mock import MagicMock
from src.dbaudit.postgres_cdc import read_changes


def test_read_changes_parses_insert_event():
    """
    Verifică faptul că read_changes parsează corect o linie de tip INSERT
    din formatul text al plugin-ului test_decoding.
    """
    mock_conn = MagicMock()
    mock_cursor = mock_conn.cursor.return_value
    mock_cursor.fetchall.return_value = [
        ("table public.test_orders: INSERT: id[integer]:1 customer_name[text]:'Ana'",),
    ]

    events = read_changes(mock_conn)

    assert len(events) == 1
    assert events[0]["table"] == "public.test_orders"
    assert events[0]["kind"] == "INSERT"
    assert "customer_name" in events[0]["columns"]


def test_read_changes_ignores_non_dml_lines():
    """
    Verifică faptul că liniile care nu se potrivesc formatului
    (ex: BEGIN/COMMIT) sunt ignorate corect, nu cauzează erori.
    """
    mock_conn = MagicMock()
    mock_cursor = mock_conn.cursor.return_value
    mock_cursor.fetchall.return_value = [
        ("BEGIN 123",),
        ("COMMIT 123",),
    ]

    events = read_changes(mock_conn)

    assert len(events) == 0


def test_read_changes_parses_update_and_delete():
    """
    Verifică parsarea corectă a UPDATE și DELETE, nu doar INSERT.
    """
    mock_conn = MagicMock()
    mock_cursor = mock_conn.cursor.return_value
    mock_cursor.fetchall.return_value = [
        ("table public.test_orders: UPDATE: id[integer]:1 amount[numeric]:200.00",),
        ("table public.test_orders: DELETE: id[integer]:1",),
    ]

    events = read_changes(mock_conn)

    assert len(events) == 2
    assert events[0]["kind"] == "UPDATE"
    assert events[1]["kind"] == "DELETE"