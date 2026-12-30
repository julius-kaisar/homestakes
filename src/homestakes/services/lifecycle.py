"""Game lifecycle: close, reopen, void, restore and delete."""

from __future__ import annotations

import sqlite3

from homestakes.db import utcnow
from homestakes.services.games import CLOSED, LIVE, GameError, get_game
from homestakes.services.ledger import game_summary


def close_game(conn: sqlite3.Connection, game_id: int, force: bool = False) -> None:
    """Close a game once its books balance, or with force when they do not."""
    game = get_game(conn, game_id)
    if game["voided"]:
        raise GameError("this game is voided - restore it before making changes")
    if game["status"] == CLOSED:
        raise GameError("this game is already closed")

    summary = game_summary(conn, game_id)
    if not summary.balanced and not force:
        raise GameError(summary.balance_message)

    with conn:
        conn.execute(
            "UPDATE game SET status = ?, ended_at = ? WHERE id = ?",
            (CLOSED, utcnow(), game_id),
        )


def reopen_game(conn: sqlite3.Connection, game_id: int) -> None:
    """Put a non-voided closed game back into play."""
    game = get_game(conn, game_id)
    if game["voided"]:
        raise GameError("this game is voided - restore it before reopening")

    with conn:
        conn.execute(
            "UPDATE game SET status = ?, ended_at = NULL WHERE id = ?",
            (LIVE, game_id),
        )


def void_game(conn: sqlite3.Connection, game_id: int, reason: str = "") -> None:
    """Keep a game's rows but exclude it from edits and stats."""
    get_game(conn, game_id)
    with conn:
        conn.execute(
            "UPDATE game SET voided = 1, void_reason = ? WHERE id = ?",
            (reason.strip(), game_id),
        )


def restore_game(conn: sqlite3.Connection, game_id: int) -> None:
    """Undo a void, keeping the game's previous status."""
    get_game(conn, game_id)
    with conn:
        conn.execute(
            "UPDATE game SET voided = 0, void_reason = '' WHERE id = ?",
            (game_id,),
        )


def delete_game(conn: sqlite3.Connection, game_id: int) -> None:
    """Permanently delete a game with its seats and transactions."""
    get_game(conn, game_id)
    with conn:
        conn.execute("DELETE FROM game WHERE id = ?", (game_id,))
