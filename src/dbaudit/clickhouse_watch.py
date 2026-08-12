def get_recent_events(client, seen_ids, limit=50):
    """
    Returnează evenimente noi din system.query_log (INSERT/CREATE/ALTER/DROP),
    excluzând orice query_id deja văzut anterior (evită repetarea la infinit).
    """
    client.command("SYSTEM FLUSH LOGS")

    query = """
        SELECT
            query_id,
            event_time,
            query_kind,
            query,
            tables
        FROM system.query_log
        WHERE type = 'QueryFinish'
          AND query_kind IN ('Insert', 'Create', 'Alter', 'Drop')
        ORDER BY event_time DESC
        LIMIT {limit:UInt32}
    """

    result = client.query(query, parameters={"limit": limit})

    columns = ["query_id", "event_time", "query_kind", "query", "tables"]
    events = []
    for row in result.result_rows:
        row_dict = dict(zip(columns, row))
        if row_dict["query_id"] not in seen_ids:
            events.append(row_dict)
            seen_ids.add(row_dict["query_id"])

    events.reverse()
    return events