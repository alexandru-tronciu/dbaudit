from src.dbaudit.watch import watch_clickhouse

watch_clickhouse("localhost", 8124, "dbaudit", "dbaudit")