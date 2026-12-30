"""Shared FastAPI dependencies."""

from __future__ import annotations

import sqlite3
from collections.abc import Iterator

from homestakes.db import connect, init_db


def get_conn() -> Iterator[sqlite3.Connection]:
    """Yield a ready SQLite connection for one request."""
    conn = connect()
    init_db(conn)
    try:
        yield conn
    finally:
        conn.close()
