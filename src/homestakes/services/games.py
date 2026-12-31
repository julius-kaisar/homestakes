"""Games and seating: create games, list them, seat and unseat players."""

from __future__ import annotations

import sqlite3

from homestakes.db import utcnow
from homestakes.services.players import PlayerError, get_player

LIVE = "live"
CLOSED = "closed"


class GameError(ValueError):
    """Raised when a game operation is invalid."""


def _clean_non_negative(name: str, value: int) -> int:
    if value < 0:
        raise GameError(f"{name} cannot be negative")
    return value


def create_game(
    conn: sqlite3.Connection,
    label: str,
    location: str = "",
    small_blind_cents: int = 0,
    big_blind_cents: int = 0,
    default_buy_in_cents: int = 0,
) -> int:
    """Create a live game and return its id."""
    clean_label = label.strip()
    if not clean_label:
        raise GameError("a game needs a label")

    small = _clean_non_negative("small blind", small_blind_cents)
    big = _clean_non_negative("big blind", big_blind_cents)
    buy_in = _clean_non_negative("default buy-in", default_buy_in_cents)

    with conn:
        cursor = conn.execute(
            """INSERT INTO game (
                   label,
                   location,
                   small_blind_cents,
                   big_blind_cents,
                   default_buy_in_cents,
                   status,
                   started_at
               )
               VALUES (?, ?, ?, ?, ?, ?, ?)""",
            (
                clean_label,
                location.strip(),
                small,
                big,
                buy_in,
                LIVE,
                utcnow(),
            ),
        )
    return int(cursor.lastrowid)


def get_game(conn: sqlite3.Connection, game_id: int) -> sqlite3.Row:
    """Return one game or raise GameError when the id is unknown."""
    row = conn.execute("SELECT * FROM game WHERE id = ?", (game_id,)).fetchone()
    if row is None:
        raise GameError(f"no game with id {game_id}")
    return row


def list_games(conn: sqlite3.Connection) -> list[sqlite3.Row]:
    """Return games with player count and buy-ins, live and active ones first."""
    return conn.execute(
        """SELECT g.*,
                  (SELECT COUNT(*)
                     FROM game_player gp
                    WHERE gp.game_id = g.id) AS player_count,
                  (SELECT COALESCE(SUM(t.amount_cents), 0)
                     FROM txn t
                    WHERE t.game_id = g.id AND t.kind = 'buy_in') AS buy_in_cents
             FROM game g
         ORDER BY (g.status = 'live' AND g.voided = 0) DESC,
                  g.started_at DESC,
                  g.id DESC"""
    ).fetchall()


def _editable_game(conn: sqlite3.Connection, game_id: int) -> sqlite3.Row:
    game = get_game(conn, game_id)
    if game["voided"]:
        raise GameError("this game is voided - restore it before making changes")
    if game["status"] == CLOSED:
        raise GameError("this game is closed - reopen it before making changes")
    return game


def _known_player(conn: sqlite3.Connection, player_id: int) -> sqlite3.Row:
    try:
        return get_player(conn, player_id)
    except PlayerError as exc:
        raise GameError(str(exc)) from exc


def seat_player(
    conn: sqlite3.Connection,
    game_id: int,
    player_id: int,
    seat: int | None = None,
) -> None:
    """Seat a player, or update their seat number if already seated."""
    _editable_game(conn, game_id)
    _known_player(conn, player_id)

    with conn:
        conn.execute(
            """INSERT INTO game_player (game_id, player_id, seat)
               VALUES (?, ?, ?)
               ON CONFLICT (game_id, player_id)
               DO UPDATE SET seat = excluded.seat""",
            (game_id, player_id, seat),
        )


def unseat_player(conn: sqlite3.Connection, game_id: int, player_id: int) -> None:
    """Remove a player from a game when they have no recorded transactions."""
    _editable_game(conn, game_id)
    _known_player(conn, player_id)

    seated = conn.execute(
        "SELECT 1 FROM game_player WHERE game_id = ? AND player_id = ?",
        (game_id, player_id),
    ).fetchone()
    if seated is None:
        raise GameError("that player is not seated in this game")

    transaction_count = conn.execute(
        "SELECT COUNT(*) FROM txn WHERE game_id = ? AND player_id = ?",
        (game_id, player_id),
    ).fetchone()[0]
    if transaction_count:
        raise GameError(
            "this player already has transactions in the game - "
            "delete those first if they were seated by mistake"
        )

    with conn:
        conn.execute(
            "DELETE FROM game_player WHERE game_id = ? AND player_id = ?",
            (game_id, player_id),
        )


def list_seats(conn: sqlite3.Connection, game_id: int) -> list[sqlite3.Row]:
    """Return seated players ordered by seat number, then name."""
    get_game(conn, game_id)
    return conn.execute(
        """SELECT p.*, gp.seat
             FROM game_player gp
             JOIN player p ON p.id = gp.player_id
            WHERE gp.game_id = ?
         ORDER BY (gp.seat IS NULL), gp.seat, p.name COLLATE NOCASE""",
        (game_id,),
    ).fetchall()
