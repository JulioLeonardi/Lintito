"""Connection seam for the dashboard read layer.

SQLite for tests and local smoke (`report.py --db ...`); Postgres for a real
deployment (set DATABASE_URL). The queries in queries.py are written once with
`:name` params and portable SQL (substr date buckets, CASE-sum counts, rates
computed in Python) — the only dialect difference is the param placeholder,
which this seam translates. Rows come back dict-like from both drivers.
"""
import os
import re
import sqlite3

_NAMED = re.compile(r":(\w+)")


def _to_pg(sql: str) -> str:
    """`:name` (sqlite) -> `%(name)s` (psycopg). Safe here: the read SQL holds
    no stray colons (no `::` casts, no time literals)."""
    return _NAMED.sub(r"%(\1)s", sql)


class Store:
    def __init__(self, conn, is_postgres: bool):
        self.conn = conn
        self._pg = is_postgres

    def execute(self, sql: str, params: dict | None = None):
        if self._pg:
            sql = _to_pg(sql)
        return self.conn.execute(sql, params or {})

    def close(self):
        self.conn.close()


def connect(db_path: str | None = None) -> Store:
    """Explicit db_path -> SQLite (tests/local). Otherwise DATABASE_URL picks
    Postgres, falling back to the ENFORCER_TELEMETRY_DB SQLite file."""
    if db_path is None:
        dsn = os.environ.get("DATABASE_URL")
        if dsn and dsn.startswith(("postgres://", "postgresql://")):
            import psycopg
            from psycopg.rows import dict_row
            return Store(psycopg.connect(dsn, row_factory=dict_row), is_postgres=True)
        db_path = os.environ.get("ENFORCER_TELEMETRY_DB", "enforcer_telemetry.db")

    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    return Store(conn, is_postgres=False)
