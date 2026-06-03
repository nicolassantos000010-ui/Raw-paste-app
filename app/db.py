"""SQLite persistence layer for pastes.

Uses the standard-library ``sqlite3`` module. Each request opens a short-lived
connection (SQLite is fast at this) and the schema is created on startup.
"""

from __future__ import annotations

import sqlite3
import time
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path

from .config import settings

_SCHEMA_PATH = Path(__file__).resolve().parent.parent / "schema.sql"


def _connect() -> sqlite3.Connection:
    conn = sqlite3.connect(settings.database_path)
    conn.row_factory = sqlite3.Row
    # Enforce sane durability / concurrency defaults.
    conn.execute("PRAGMA journal_mode=WAL;")
    conn.execute("PRAGMA foreign_keys=ON;")
    return conn


@contextmanager
def get_conn() -> Iterator[sqlite3.Connection]:
    conn = _connect()
    try:
        yield conn
        conn.commit()
    finally:
        conn.close()


def init_db() -> None:
    """Create the schema if it does not yet exist."""
    schema = _SCHEMA_PATH.read_text(encoding="utf-8")
    with get_conn() as conn:
        conn.executescript(schema)


def insert_paste(
    *,
    paste_id: str,
    content: str,
    language: str | None,
    delete_token_hash: str,
    expires_at: int | None,
) -> None:
    with get_conn() as conn:
        conn.execute(
            """
            INSERT INTO pastes (id, content, language, delete_token_hash, created_at, expires_at)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (
                paste_id,
                content,
                language,
                delete_token_hash,
                int(time.time()),
                expires_at,
            ),
        )


def get_paste(paste_id: str) -> sqlite3.Row | None:
    """Return a live (non-expired) paste row, or None.

    Expired rows are deleted lazily on access and treated as missing.
    """
    now = int(time.time())
    with get_conn() as conn:
        row = conn.execute("SELECT * FROM pastes WHERE id = ?", (paste_id,)).fetchone()
        if row is None:
            return None
        if row["expires_at"] is not None and row["expires_at"] <= now:
            conn.execute("DELETE FROM pastes WHERE id = ?", (paste_id,))
            return None
        return row


def increment_views(paste_id: str) -> None:
    with get_conn() as conn:
        conn.execute("UPDATE pastes SET views = views + 1 WHERE id = ?", (paste_id,))


def delete_paste(paste_id: str) -> bool:
    with get_conn() as conn:
        cur = conn.execute("DELETE FROM pastes WHERE id = ?", (paste_id,))
        return cur.rowcount > 0


def purge_expired() -> int:
    """Delete all expired pastes. Returns the number removed."""
    now = int(time.time())
    with get_conn() as conn:
        cur = conn.execute(
            "DELETE FROM pastes WHERE expires_at IS NOT NULL AND expires_at <= ?",
            (now,),
        )
        return cur.rowcount
