"""CSV and JSON exports of the Home Stakes ledger."""

from __future__ import annotations

import csv
import io
import sqlite3

from fastapi import APIRouter, Depends
from fastapi.responses import JSONResponse, Response

from homestakes import __version__
from homestakes.db import utcnow
from homestakes.deps import get_conn
from homestakes.services.games import list_games
from homestakes.services.ledger import game_summary

router = APIRouter(prefix="/export", tags=["exports"])

GAMES_CSV_COLUMNS = [
    "id",
    "label",
    "location",
    "status",
    "voided",
    "void_reason",
    "started_at",
    "ended_at",
    "small_blind_cents",
    "big_blind_cents",
    "default_buy_in_cents",
    "players",
    "total_buy_in_cents",
    "total_cash_out_cents",
    "total_adjustment_cents",
    "discrepancy_cents",
    "balanced",
]


@router.get("/games.csv")
def export_games_csv(conn: sqlite3.Connection = Depends(get_conn)) -> Response:
    """Download one summary row per game."""
    buffer = io.StringIO()
    writer = csv.writer(buffer, lineterminator="\n")
    writer.writerow(GAMES_CSV_COLUMNS)
    for game in sorted(list_games(conn), key=lambda row: row["id"]):
        summary = game_summary(conn, game["id"])
        writer.writerow(
            [
                game["id"],
                game["label"],
                game["location"],
                game["status"],
                "yes" if game["voided"] else "no",
                game["void_reason"],
                game["started_at"],
                game["ended_at"] or "",
                game["small_blind_cents"],
                game["big_blind_cents"],
                game["default_buy_in_cents"],
                game["player_count"],
                summary.total_buy_in_cents,
                summary.total_cash_out_cents,
                summary.total_adjustment_cents,
                summary.discrepancy_cents,
                "yes" if summary.balanced else "no",
            ]
        )
    return Response(
        content=buffer.getvalue(),
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": 'attachment; filename="games.csv"'},
    )


def _table_rows(conn: sqlite3.Connection, sql: str) -> list[dict[str, object]]:
    return [dict(row) for row in conn.execute(sql).fetchall()]


@router.get("/backup.json")
def export_backup(conn: sqlite3.Connection = Depends(get_conn)) -> JSONResponse:
    """Download every table as a JSON backup."""
    payload = {
        "exported_at": utcnow(),
        "version": __version__,
        "players": _table_rows(conn, "SELECT * FROM player ORDER BY id"),
        "games": _table_rows(conn, "SELECT * FROM game ORDER BY id"),
        "game_players": _table_rows(
            conn, "SELECT * FROM game_player ORDER BY game_id, player_id"
        ),
        "transactions": _table_rows(conn, "SELECT * FROM txn ORDER BY id"),
    }
    return JSONResponse(
        content=payload,
        headers={"Content-Disposition": 'attachment; filename="homestakes-backup.json"'},
    )
