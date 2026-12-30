"""Player statistics across closed, non-voided games."""

from __future__ import annotations

import sqlite3
from collections import defaultdict
from dataclasses import dataclass

from homestakes.services.players import get_player, list_players


@dataclass(frozen=True)
class PlayerStats:
    player_id: int
    name: str
    games_played: int
    net_cents: int
    best_game_cents: int
    worst_game_cents: int
    wins: int
    win_rate: float


def _game_nets(conn: sqlite3.Connection) -> dict[int, list[int]]:
    """Return each player's net for every closed, non-voided game they played."""
    rows = conn.execute(
        """SELECT t.player_id AS player_id,
                  t.game_id AS game_id,
                  SUM(
                      CASE t.kind
                          WHEN 'buy_in' THEN -t.amount_cents
                          WHEN 'cash_out' THEN t.amount_cents
                          WHEN 'adjustment' THEN t.amount_cents
                          ELSE 0
                      END
                  ) AS net_cents
             FROM txn t
             JOIN game g ON g.id = t.game_id
            WHERE g.status = 'closed' AND g.voided = 0
         GROUP BY t.player_id, t.game_id
         ORDER BY t.player_id, t.game_id"""
    ).fetchall()

    by_player: dict[int, list[int]] = defaultdict(list)
    for row in rows:
        by_player[row["player_id"]].append(row["net_cents"])
    return by_player


def _stats_for(player: sqlite3.Row, nets: list[int]) -> PlayerStats:
    games_played = len(nets)
    wins = sum(1 for net in nets if net > 0)
    return PlayerStats(
        player_id=player["id"],
        name=player["name"],
        games_played=games_played,
        net_cents=sum(nets),
        best_game_cents=max(nets, default=0),
        worst_game_cents=min(nets, default=0),
        wins=wins,
        win_rate=wins / games_played if games_played else 0.0,
    )


def all_player_stats(conn: sqlite3.Connection) -> list[PlayerStats]:
    """Return stats for every player, ordered by name."""
    by_player = _game_nets(conn)
    return [
        _stats_for(player, by_player.get(player["id"], []))
        for player in list_players(conn)
    ]


def player_stats(conn: sqlite3.Connection, player_id: int) -> PlayerStats:
    """Return one player's stats, raising PlayerError when the id is unknown."""
    player = get_player(conn, player_id)
    nets = _game_nets(conn).get(player_id, [])
    return _stats_for(player, nets)


@dataclass(frozen=True)
class GameHistoryRow:
    game_id: int
    label: str
    started_at: str
    net_cents: int


def player_game_history(conn: sqlite3.Connection, player_id: int) -> list[GameHistoryRow]:
    """Return a player's results in closed, non-voided games, newest first."""
    get_player(conn, player_id)
    rows = conn.execute(
        """SELECT g.id AS game_id,
                  g.label AS label,
                  g.started_at AS started_at,
                  SUM(
                      CASE t.kind
                          WHEN 'buy_in' THEN -t.amount_cents
                          WHEN 'cash_out' THEN t.amount_cents
                          WHEN 'adjustment' THEN t.amount_cents
                          ELSE 0
                      END
                  ) AS net_cents
             FROM txn t
             JOIN game g ON g.id = t.game_id
            WHERE t.player_id = ? AND g.status = 'closed' AND g.voided = 0
         GROUP BY g.id, g.label, g.started_at
         ORDER BY g.started_at DESC, g.id DESC""",
        (player_id,),
    ).fetchall()
    return [
        GameHistoryRow(
            game_id=row["game_id"],
            label=row["label"],
            started_at=row["started_at"],
            net_cents=row["net_cents"],
        )
        for row in rows
    ]
