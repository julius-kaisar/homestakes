"""Buy-ins, cash-outs, adjustments and game summaries."""

from __future__ import annotations

import sqlite3
from dataclasses import dataclass

from homestakes.db import utcnow
from homestakes.money import format_money, parse_money
from homestakes.services.games import CLOSED, GameError, get_game

BUY_IN = "buy_in"
CASH_OUT = "cash_out"
ADJUSTMENT = "adjustment"
KINDS = (BUY_IN, CASH_OUT, ADJUSTMENT)

__all__ = [
    "ADJUSTMENT",
    "BUY_IN",
    "CASH_OUT",
    "KINDS",
    "GameSummary",
    "LedgerError",
    "PlayerResult",
    "adjustment",
    "buy_in",
    "cash_out",
    "delete_txn",
    "format_money",
    "game_summary",
    "game_transactions",
    "parse_money",
    "record",
]


class LedgerError(ValueError):
    """Raised when a ledger operation is invalid."""


@dataclass(frozen=True)
class PlayerResult:
    player_id: int
    name: str
    buy_in_cents: int
    cash_out_cents: int
    adjustment_cents: int
    net_cents: int


@dataclass(frozen=True)
class GameSummary:
    game_id: int
    status: str
    voided: bool
    results: list[PlayerResult]
    total_buy_in_cents: int
    total_cash_out_cents: int
    total_adjustment_cents: int
    discrepancy_cents: int
    balanced: bool
    balance_message: str
    awaiting_cash_out: list[str]


def _ledger_game(conn: sqlite3.Connection, game_id: int) -> sqlite3.Row:
    try:
        return get_game(conn, game_id)
    except GameError as exc:
        raise LedgerError(str(exc)) from exc


def _validate_amount(kind: str, amount_cents: int) -> None:
    if kind not in KINDS:
        raise LedgerError(f"{kind!r} is not one of {', '.join(KINDS)}")
    if kind == BUY_IN and amount_cents <= 0:
        raise LedgerError("a buy-in must be more than zero")
    if kind == CASH_OUT and amount_cents < 0:
        raise LedgerError("a cash-out cannot be negative")
    if kind == ADJUSTMENT and amount_cents == 0:
        raise LedgerError("an adjustment cannot be zero")


def record(
    conn: sqlite3.Connection,
    game_id: int,
    player_id: int,
    kind: str,
    amount_cents: int,
    note: str = "",
) -> int:
    """Record one ledger entry for a seated player and return its id."""
    _validate_amount(kind, amount_cents)
    game = _ledger_game(conn, game_id)

    if game["voided"]:
        raise LedgerError("this game is voided - restore it before recording anything")
    if game["status"] == CLOSED:
        raise LedgerError("this game is closed - reopen it before recording anything")

    seated = conn.execute(
        "SELECT 1 FROM game_player WHERE game_id = ? AND player_id = ?",
        (game_id, player_id),
    ).fetchone()
    if seated is None:
        raise LedgerError("that player is not in this game")

    with conn:
        cursor = conn.execute(
            """INSERT INTO txn (game_id, player_id, kind, amount_cents, note, created_at)
               VALUES (?, ?, ?, ?, ?, ?)""",
            (game_id, player_id, kind, amount_cents, note.strip(), utcnow()),
        )
    return int(cursor.lastrowid)


def buy_in(
    conn: sqlite3.Connection,
    game_id: int,
    player_id: int,
    amount_cents: int,
    note: str = "",
) -> int:
    return record(conn, game_id, player_id, BUY_IN, amount_cents, note)


def cash_out(
    conn: sqlite3.Connection,
    game_id: int,
    player_id: int,
    amount_cents: int,
    note: str = "",
) -> int:
    return record(conn, game_id, player_id, CASH_OUT, amount_cents, note)


def adjustment(
    conn: sqlite3.Connection,
    game_id: int,
    player_id: int,
    amount_cents: int,
    note: str = "",
) -> int:
    return record(conn, game_id, player_id, ADJUSTMENT, amount_cents, note)


def delete_txn(conn: sqlite3.Connection, txn_id: int, game_id: int | None = None) -> None:
    """Delete a transaction while its game is editable.

    When ``game_id`` is given the transaction must belong to that game.
    """
    row = conn.execute(
        """SELECT t.id, g.status, g.voided
             FROM txn t
             JOIN game g ON g.id = t.game_id
            WHERE t.id = ? AND (? IS NULL OR t.game_id = ?)""",
        (txn_id, game_id, game_id),
    ).fetchone()
    if row is None:
        raise LedgerError(f"no transaction with id {txn_id}")
    if row["voided"]:
        raise LedgerError("this game is voided - restore it before making changes")
    if row["status"] == CLOSED:
        raise LedgerError("this game is closed - reopen it before making changes")

    with conn:
        conn.execute("DELETE FROM txn WHERE id = ?", (txn_id,))


def game_transactions(conn: sqlite3.Connection, game_id: int) -> list[sqlite3.Row]:
    """Return a game's transactions with player names, oldest first."""
    _ledger_game(conn, game_id)
    return conn.execute(
        """SELECT t.*, p.name AS player_name
             FROM txn t
             JOIN player p ON p.id = t.player_id
            WHERE t.game_id = ?
         ORDER BY t.created_at, t.id""",
        (game_id,),
    ).fetchall()


def game_summary(conn: sqlite3.Connection, game_id: int) -> GameSummary:
    """Compute per-player results and the table balance for a game."""
    game = _ledger_game(conn, game_id)

    rows = conn.execute(
        """SELECT p.id AS player_id,
                  p.name AS name,
                  MIN(gp.seat) AS seat,
                  COALESCE(
                      SUM(CASE WHEN t.kind = 'buy_in' THEN t.amount_cents END), 0
                  ) AS buy_in_cents,
                  COALESCE(
                      SUM(CASE WHEN t.kind = 'cash_out' THEN t.amount_cents END), 0
                  ) AS cash_out_cents,
                  COALESCE(
                      SUM(CASE WHEN t.kind = 'adjustment' THEN t.amount_cents END), 0
                  ) AS adjustment_cents,
                  SUM(CASE WHEN t.kind = 'cash_out' THEN 1 ELSE 0 END)
                      AS cash_out_count
             FROM game_player gp
             JOIN player p ON p.id = gp.player_id
             LEFT JOIN txn t
               ON t.game_id = gp.game_id AND t.player_id = gp.player_id
            WHERE gp.game_id = ?
         GROUP BY gp.game_id, gp.player_id
         ORDER BY (seat IS NULL), seat, p.name COLLATE NOCASE""",
        (game_id,),
    ).fetchall()

    results: list[PlayerResult] = []
    awaiting_cash_out: list[str] = []
    for row in rows:
        net = row["cash_out_cents"] + row["adjustment_cents"] - row["buy_in_cents"]
        results.append(
            PlayerResult(
                player_id=row["player_id"],
                name=row["name"],
                buy_in_cents=row["buy_in_cents"],
                cash_out_cents=row["cash_out_cents"],
                adjustment_cents=row["adjustment_cents"],
                net_cents=net,
            )
        )
        if row["cash_out_count"] == 0:
            awaiting_cash_out.append(row["name"])

    total_buy_in = sum(result.buy_in_cents for result in results)
    total_cash_out = sum(result.cash_out_cents for result in results)
    total_adjustment = sum(result.adjustment_cents for result in results)
    discrepancy = total_cash_out + total_adjustment - total_buy_in

    if discrepancy == 0:
        message = "The table balances."
    elif discrepancy < 0:
        message = f"The table is short by {format_money(abs(discrepancy))}."
    else:
        message = f"The table is over by {format_money(discrepancy)}."

    return GameSummary(
        game_id=game_id,
        status=game["status"],
        voided=bool(game["voided"]),
        results=results,
        total_buy_in_cents=total_buy_in,
        total_cash_out_cents=total_cash_out,
        total_adjustment_cents=total_adjustment,
        discrepancy_cents=discrepancy,
        balanced=discrepancy == 0,
        balance_message=message,
        awaiting_cash_out=awaiting_cash_out,
    )
