"""Monte Carlo equity and pot odds for Texas Hold'em."""

from __future__ import annotations

import math
import random
from collections.abc import Sequence
from dataclasses import dataclass

from homestakes.cards import Card, parse_cards, remaining_deck
from homestakes.evaluator import score_cards

MIN_OPPONENTS = 1
MAX_OPPONENTS = 9
MIN_TRIALS = 1_000
MAX_TRIALS = 200_000
DEFAULT_TRIALS = 20_000

_STREETS = {0: "preflop", 3: "flop", 4: "turn", 5: "river"}


class OddsError(ValueError):
    """Raised when an odds request is invalid."""


@dataclass(frozen=True)
class EquityResult:
    win: int
    tie: int
    lose: int
    equity: float
    margin_of_error: float
    trials: int
    street: str


@dataclass(frozen=True)
class PotOddsResult:
    pot_before_bet_cents: int
    bet_to_call_cents: int
    required_equity: float
    worth_calling: bool


def simulate_equity(
    hole: Sequence[Card | str],
    board: Sequence[Card | str] = (),
    opponents: int = 1,
    trials: int = DEFAULT_TRIALS,
    seed: int | None = None,
) -> EquityResult:
    """Estimate hero equity against random opponent hands by Monte Carlo."""
    hole_items = list(hole)
    board_items = list(board)
    if len(hole_items) != 2:
        raise OddsError("hole cards must be exactly 2")
    if len(board_items) not in _STREETS:
        raise OddsError("the board needs 0, 3, 4 or 5 cards")
    if not MIN_OPPONENTS <= opponents <= MAX_OPPONENTS:
        raise OddsError("opponents must be between 1 and 9")
    if not MIN_TRIALS <= trials <= MAX_TRIALS:
        raise OddsError("trials must be between 1,000 and 200,000")

    all_cards = parse_cards([*hole_items, *board_items])
    hole_cards = all_cards[:2]
    board_cards = all_cards[2:]

    deck = remaining_deck(all_cards)
    missing_board = 5 - len(board_cards)
    needed = missing_board + 2 * opponents
    if needed > len(deck):
        raise OddsError("not enough cards left in the deck for that deal")

    rng = random.Random(seed)
    wins = ties = losses = 0
    equity_units = 0.0

    for _ in range(trials):
        drawn = rng.sample(deck, needed)
        full_board = board_cards + drawn[:missing_board]
        opponent_pool = drawn[missing_board:]

        hero_score = score_cards([*hole_cards, *full_board])
        opponent_scores = [
            score_cards(
                [
                    opponent_pool[2 * index],
                    opponent_pool[2 * index + 1],
                    *full_board,
                ]
            )
            for index in range(opponents)
        ]
        best_opponent = max(opponent_scores)

        if hero_score > best_opponent:
            wins += 1
            equity_units += 1.0
        elif hero_score == best_opponent:
            ties += 1
            tied_opponents = sum(1 for score in opponent_scores if score == hero_score)
            equity_units += 1.0 / (1 + tied_opponents)
        else:
            losses += 1

    equity = equity_units / trials
    margin = math.sqrt(equity * (1.0 - equity) / trials)
    return EquityResult(
        win=wins,
        tie=ties,
        lose=losses,
        equity=equity,
        margin_of_error=margin,
        trials=trials,
        street=_STREETS[len(board_cards)],
    )


def required_equity(pot_before_bet_cents: int, bet_to_call_cents: int) -> float:
    """Return the equity needed to profitably call a bet."""
    if pot_before_bet_cents <= 0:
        raise OddsError("the pot before the bet must be more than zero")
    if bet_to_call_cents <= 0:
        raise OddsError("the bet to call must be more than zero")
    return bet_to_call_cents / (pot_before_bet_cents + 2 * bet_to_call_cents)


def pot_odds(
    pot_before_bet_cents: int,
    bet_to_call_cents: int,
    estimated_equity: float,
) -> PotOddsResult:
    """Compare estimated equity with the price of a call."""
    required = required_equity(pot_before_bet_cents, bet_to_call_cents)
    if not 0.0 <= estimated_equity <= 1.0:
        raise OddsError("estimated equity must be between 0 and 1")

    return PotOddsResult(
        pot_before_bet_cents=pot_before_bet_cents,
        bet_to_call_cents=bet_to_call_cents,
        required_equity=required,
        worth_calling=estimated_equity >= required,
    )
