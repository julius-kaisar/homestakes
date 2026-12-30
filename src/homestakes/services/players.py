"""Player roster: create, list and fetch players."""

from __future__ import annotations

import sqlite3

from homestakes.db import utcnow


class PlayerError(ValueError):
    """Raised when a player operation is invalid."""


def create_player(conn: sqlite3.Connection, name: str, notes: str = "") -> int:
    """Add a player with a unique, case-insensitive name and return its id."""
    clean_name = name.strip()
    if not clean_name:
        raise PlayerError("a player needs a name")

    try:
        with conn:
            cursor = conn.execute(
                "INSERT INTO player (name, notes, created_at) VALUES (?, ?, ?)",
                (clean_name, notes.strip(), utcnow()),
            )
    except sqlite3.IntegrityError as exc:
        raise PlayerError(f"there is already a player called {clean_name!r}") from exc

    return int(cursor.lastrowid)


def list_players(conn: sqlite3.Connection) -> list[sqlite3.Row]:
    """Return every player ordered by name, ignoring case."""
    return conn.execute(
        "SELECT * FROM player ORDER BY name COLLATE NOCASE, id"
    ).fetchall()


def get_player(conn: sqlite3.Connection, player_id: int) -> sqlite3.Row:
    """Return one player or raise PlayerError when the id is unknown."""
    row = conn.execute("SELECT * FROM player WHERE id = ?", (player_id,)).fetchone()
    if row is None:
        raise PlayerError(f"no player with id {player_id}")
    return row
