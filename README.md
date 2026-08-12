# dbaudit

A tool that watches PostgreSQL and ClickHouse and tells you, in real time,
what changed — every row inserted, updated, deleted, and every table
created, altered, or dropped. Everything lands in one table, so "what
happened between 10:00 and 10:05, on either database" has a direct answer
instead of requiring two different log formats stitched together by hand.

## The problem this solves

Query monitoring tools tell you what ran and how long it took. They don't
tell you, at a glance, what *changed*. If a colleague drops a column at
2am, or a migration script silently alters a table it shouldn't have
touched, the usual way to find out is by luck, or by diffing a schema dump
against another schema dump from a week ago. `dbaudit` exists so that
question has a direct answer: one table, ordered by time, both engines.

## A mistake worth mentioning first

Early in development, the PostgreSQL watcher was reading every change on
the database it was connected to — including its own writes to
`audit_history`. Every event it logged became a new event to log, which
became another, endlessly; the history table grew by thousands of rows in
seconds before anyone noticed. The fix is a two-line exclusion (skip
`audit_history` and `ddl_log` in the change-processing loop), but it's
worth mentioning because it's the kind of bug that's obvious only after
watching it happen: any tool that observes a database for changes, and
also writes to that same database, has to be told explicitly not to watch
itself.

## PostgreSQL: two mechanisms, one watcher

PostgreSQL has no single API that reports both row-level and structural
changes, so two separate mechanisms feed the same output:

![Cum funcționează partea de PostgreSQL](docs/architecture-postgres-detail.svg)

Row changes come from **logical replication** — a replication slot decodes
the write-ahead log through the `test_decoding` plugin, which ships with
PostgreSQL by default and needs no extra installation. This is the same
category of mechanism CDC tools like Debezium use internally.

Structural changes don't appear in the replication stream at all —
PostgreSQL simply doesn't emit them there — so they're caught with two
**event triggers** instead: one on `ddl_command_end` for creates and
alters, one on `sql_drop` for drops (the two fire at different points in
PostgreSQL's DDL lifecycle, so a single trigger can't cover both). Both
write into a small table, `ddl_log`, which the watcher reads
incrementally, tracking the last row it processed.

One detail that mattered in practice: the drop trigger initially logged
every object PostgreSQL touches when a table is dropped, including the
implicit data type PostgreSQL creates for every table — so one `DROP
TABLE` produced three log rows instead of one. Filtering to a specific set
of object types (table, view, index, sequence, function, schema) fixed it.

## ClickHouse: nothing extra to build

![Cum funcționează partea de ClickHouse](docs/architecture-clickhouse-detail.svg)

ClickHouse already logs every statement it runs, data or DDL, into
`system.query_log` — no separate mechanism needed. The watcher polls that
table, filters to `Insert` / `Create` / `Alter` / `Drop`, and tracks which
`query_id` values it has already reported, since ClickHouse doesn't expose
a reliable "since this timestamp" cursor for this table but does give
every query a stable ID. Because `query_log` only flushes to disk every
few seconds by default, each poll issues `SYSTEM FLUSH LOGS` first, or
recent activity wouldn't show up for a while.

## One history table, not two

Both watchers write into the same PostgreSQL table, `audit_history` — not
a table per engine, and not a local file. The first version used a local
SQLite file, which worked until two watcher processes tried to write
concurrently: SQLite locks the whole file per write, so two processes
plus Grafana reading became a source of stalls. PostgreSQL doesn't have
that problem, and it turns `audit_history` into an ordinary Grafana data
source with no extra plugin needed.

The replication slot also **doesn't get dropped when the watcher stops**.
An earlier version cleaned it up on exit, which meant anything that
happened while the watcher wasn't running was gone — no different from not
auditing at all during that window. Now the slot is created once and left
alone; PostgreSQL retains the relevant WAL for it regardless of whether
anything is actively reading, and the watcher resumes from where it left
off the next time it starts.

## What it looks like running

Two long-running processes, one per engine, printing events as they're
detected — green for inserts, yellow for updates, red for deletes, magenta
for anything structural:

![Output PostgreSQL](docs/terminal-postgres-watch.svg)

![Output ClickHouse](docs/terminal-clickhouse-watch.svg)

And the same data, live, in Grafana — a table of recent events next to a
per-hour count broken down by engine:

![Dashboard Grafana](docs/grafana-dashboard-mockup.svg)

## Getting it running

```
docker compose up -d
```

Three containers: PostgreSQL (`wal_level=logical`, `pg_stat_statements`),
ClickHouse, Grafana. On first boot PostgreSQL runs `sql/init.sql`, which
creates `ddl_log`, `audit_history`, and both event triggers — nothing
manual needed on a fresh clone.

```
pip install -e .
```

Python 3.11+.

Then, in separate terminals:

```
python run_watch.py                # PostgreSQL
python run_watch_clickhouse.py     # ClickHouse
```

Ctrl+C stops the printing but leaves the PostgreSQL replication slot in
place, for the reason above.

## Querying the history directly

```sql
-- everything from the last hour, either engine
SELECT * FROM audit_history
WHERE created_at > now() - interval '1 hour'
ORDER BY created_at DESC;

-- structural changes only
SELECT * FROM audit_history
WHERE query_type IN ('CREATE TABLE', 'ALTER TABLE', 'DROP', 'Create', 'Alter', 'Drop')
ORDER BY created_at DESC;
```

Grafana itself is at `localhost:3001` (`admin` / `admin`, set in
`docker-compose.yml`, so there's no first-run signup screen). Add
PostgreSQL as a data source — host `postgres:5432`, database
`dbaudit_demo` — and it queries `audit_history` like any other table.

## Tests

```
pip install -e ".[dev]"
pytest tests/ -v
```

Tests mock the database connections and check the parsing logic (turning a
raw `test_decoding` line into a structured event) rather than the live
infrastructure, so they run without Docker.

## Layout

```
dbaudit/
├── docker-compose.yml
├── sql/init.sql              # tables + event triggers, applied on first boot
├── .env.example
├── run_watch.py
├── run_watch_clickhouse.py
├── docs/                      # diagrams and screenshots referenced above
├── src/dbaudit/
│   ├── postgres_cdc.py       # replication slot, WAL decoding
│   ├── postgres_ddl.py       # reads ddl_log
│   ├── clickhouse_watch.py   # reads system.query_log
│   ├── history.py            # audit_history read/write
│   └── watch.py              # the two watcher loops
└── tests/
    └── test_postgres_cdc.py
```

## License

MIT