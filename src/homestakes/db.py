"""SQLite connection helpers and schema initialisation."""

from __future__ import annotations

import os
import sqlite3
from datetime import UTC, datetime
from pathlib import Path

DEFAULT_DB_PATH = Path("data/homestakes.db")
ENV_DB_VAR = "HOMESTAKES_DB"
SCHEMA_PATH = Path(__file__).with_name("schema.sql")


def utcnow() -> str:
    """Return the current UTC time as an ISO-8601 string."""
    return datetime.now(UTC).isoformat(timespec="seconds").replace("+00:00", "Z")


def resolve_db_path(path: str | Path | None = None) -> str | Path:
    """Pick the database path from an argument, environment or the default."""
    if path is not None:
        return path
    configured = os.environ.get(ENV_DB_VAR, "").strip()
    return configured or DEFAULT_DB_PATH


def connect(path: str | Path | None = None) -> sqlite3.Connection:
    """Open a connection with row access by name, foreign keys and WAL."""
    resolved = resolve_db_path(path)
    is_memory = str(resolved) == ":memory:"

    if not is_memory:
        db_file = Path(resolved)
        db_file.parent.mkdir(parents=True, exist_ok=True)
        conn = sqlite3.connect(db_file)
    else:
        conn = sqlite3.connect(":memory:")

    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    if not is_memory:
        conn.execute("PRAGMA journal_mode = WAL")
    return conn


def init_db(conn: sqlite3.Connection) -> None:
    """Create any missing tables and indexes. Safe to call repeatedly."""
    conn.executescript(SCHEMA_PATH.read_text(encoding="utf-8"))
    conn.commit()
