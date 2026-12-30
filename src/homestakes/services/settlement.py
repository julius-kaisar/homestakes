"""Settlement: work out who pays whom to square the table."""

from __future__ import annotations

import sqlite3
from dataclasses import dataclass

from homestakes.services.ledger import GameSummary, game_summary


@dataclass(frozen=True)
class Payment:
    from_player_id: int
    from_name: str
    to_player_id: int
    to_name: str
    amount_cents: int


@dataclass(frozen=True)
class Settlement:
    game_id: int
    balanced: bool
    discrepancy_cents: int
    payments: list[Payment]


@dataclass
class _Balance:
    player_id: int
    name: str
    remaining_cents: int


def _sort_key(row: _Balance) -> tuple[int, int]:
    # Largest amount first, then lowest player id for a stable order.
    return (-row.remaining_cents, row.player_id)


def _balances(summary: GameSummary) -> tuple[list[_Balance], list[_Balance]]:
    winners: list[_Balance] = []
    losers: list[_Balance] = []
    for result in summary.results:
        if result.net_cents > 0:
            winners.append(_Balance(result.player_id, result.name, result.net_cents))
        elif result.net_cents < 0:
            losers.append(_Balance(result.player_id, result.name, -result.net_cents))

    winners.sort(key=_sort_key)
    losers.sort(key=_sort_key)
    return winners, losers


def settle(conn: sqlite3.Connection, game_id: int) -> Settlement:
    """Compute a deterministic payment list for a balanced game."""
    summary = game_summary(conn, game_id)
    if not summary.balanced:
        return Settlement(
            game_id=game_id,
            balanced=False,
            discrepancy_cents=summary.discrepancy_cents,
            payments=[],
        )

    winners, losers = _balances(summary)
    payments: list[Payment] = []
    winner_index = 0
    loser_index = 0

    while loser_index < len(losers) and winner_index < len(winners):
        loser = losers[loser_index]
        winner = winners[winner_index]
        amount = min(loser.remaining_cents, winner.remaining_cents)

        payments.append(
            Payment(
                from_player_id=loser.player_id,
                from_name=loser.name,
                to_player_id=winner.player_id,
                to_name=winner.name,
                amount_cents=amount,
            )
        )

        loser.remaining_cents -= amount
        winner.remaining_cents -= amount
        if loser.remaining_cents == 0:
            loser_index += 1
        if winner.remaining_cents == 0:
            winner_index += 1

    return Settlement(
        game_id=game_id,
        balanced=True,
        discrepancy_cents=0,
        payments=payments,
    )
