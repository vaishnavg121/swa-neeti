"""PostgreSQL behind the small part of the sqlite3 interface the repositories use.

The repositories contain one set of SQL. This module adapts it: ``?`` placeholders, the
insertion-order column (``rowid`` in SQLite, ``seq`` here), and values returned as the same
plain strings SQLite returns.

A ``PostgresDatabase`` made ``for_user`` runs every statement as the restricted role
``swaneeti_api`` with the person's id set for the transaction, so the row level security
policies apply on top of the ownership checks in the repositories.
"""
from __future__ import annotations

import logging
import re
import threading
from contextlib import contextmanager
from datetime import datetime, timezone
from functools import lru_cache
from pathlib import Path
from uuid import UUID

logger = logging.getLogger("app.domain.postgres")

SCHEMA = "swaneeti"
MIGRATIONS = Path(__file__).parent / "migrations_postgres"
_MIGRATION_LOCK = 7_240_117


@lru_cache(maxsize=512)
def _translate(sql: str) -> str:
    return re.sub(r"\browid\b", "seq", sql.replace("%", "%%").replace("?", "%s"))


def _plain(value):
    if isinstance(value, UUID):
        return str(value)
    if isinstance(value, datetime):
        return value.astimezone(timezone.utc).strftime("%Y-%m-%d %H:%M:%S")
    return value


class _Cursor:
    """Rows are read before the connection goes back to the pool."""

    def __init__(self, database: "PostgresDatabase"):
        self._database = database
        self._rows: list[tuple] = []
        self.rowcount = -1
        self.description: list[tuple] | None = None

    def execute(self, sql: str, params=()) -> "_Cursor":
        with self._database._connection() as connection:
            cursor = connection.execute(_translate(sql), tuple(params))
            self.rowcount = cursor.rowcount
            self.description = [(column.name,) for column in cursor.description] if cursor.description else None
            self._rows = [tuple(_plain(value) for value in row) for row in cursor.fetchall()] if cursor.description else []
        return self

    def fetchone(self):
        return self._rows.pop(0) if self._rows else None

    def fetchall(self) -> list[tuple]:
        rows, self._rows = self._rows, []
        return rows


class PostgresDatabase:
    def __init__(self, pool, user_id: str | None = None):
        self._pool = pool
        self._user_id = user_id
        self._local = threading.local()

    def for_user(self, user_id: str) -> "PostgresDatabase":
        return PostgresDatabase(self._pool, user_id)

    @contextmanager
    def transaction(self):
        """All statements inside succeed together or not at all."""
        if getattr(self._local, "connection", None) is not None:
            yield
            return
        with self._pool.connection() as connection:  # commits, or rolls back on an exception
            if self._user_id is not None:
                connection.execute("SELECT set_config('role', 'swaneeti_api', true), set_config('app.user_id', %s, true)", (self._user_id,))
            self._local.connection = connection
            try:
                yield
            finally:
                self._local.connection = None

    @contextmanager
    def _connection(self):
        with self.transaction():
            yield self._local.connection

    def cursor(self) -> _Cursor:
        return _Cursor(self)

    def execute(self, sql: str, params=()) -> _Cursor:
        return _Cursor(self).execute(sql, params)

    def close(self) -> None:
        """Connections belong to the pool; nothing to do per repository."""


def _configure(connection) -> None:
    connection.execute(f"SET search_path TO {SCHEMA}")
    connection.execute("SET timezone TO 'UTC'")
    connection.commit()


def open_pool(url: str, max_size: int = 5):
    from psycopg import ClientCursor
    from psycopg_pool import ConnectionPool
    # Parameters are bound by the client: no prepared statements, which connection poolers
    # do not keep between sessions.
    return ConnectionPool(
        url, min_size=1, max_size=max_size, timeout=20, max_idle=300, open=True, configure=_configure,
        check=ConnectionPool.check_connection,
        kwargs={"cursor_factory": ClientCursor, "connect_timeout": 15, "application_name": "swaneeti-api"},
    )


def migrate(pool) -> list[int]:
    """Apply the numbered files that have not run yet. Safe when two servers start together."""
    applied: list[int] = []
    with pool.connection() as connection:
        connection.execute("SELECT pg_advisory_xact_lock(%s)", (_MIGRATION_LOCK,))
        connection.execute(f"CREATE SCHEMA IF NOT EXISTS {SCHEMA}")
        connection.execute("CREATE TABLE IF NOT EXISTS schema_migrations (version integer PRIMARY KEY, description text NOT NULL, applied_at timestamptz NOT NULL DEFAULT now())")
        done = {row[0] for row in connection.execute("SELECT version FROM schema_migrations").fetchall()}
        for file in sorted(MIGRATIONS.glob("*.sql")):
            version = int(file.name.split("_")[0])
            if version in done:
                continue
            connection.execute(file.read_text(encoding="utf-8"))
            connection.execute("INSERT INTO schema_migrations (version, description) VALUES (%s, %s)", (version, file.name))
            applied.append(version)
            logger.info("[MIGRATION] applied %s", file.name)
    return applied
