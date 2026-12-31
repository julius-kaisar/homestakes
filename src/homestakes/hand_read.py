"""Readable made-hand names and draws for the odds calculator."""

from __future__ import annotations

from collections import Counter
from collections.abc import Sequence
from dataclasses import dataclass

from homestakes.cards import Card, parse_cards
from homestakes.evaluator import (
    FLUSH,
    FOUR_OF_A_KIND,
    FULL_HOUSE,
    HIGH_CARD,
    ONE_PAIR,
    STRAIGHT,
    STRAIGHT_FLUSH,
    THREE_OF_A_KIND,
    TWO_PAIR,
    evaluate,
)

_RANK_SINGULAR = {
    2: "two",
    3: "three",
    4: "four",
    5: "five",
    6: "six",
    7: "seven",
    8: "eight",
    9: "nine",
    10: "ten",
    11: "jack",
    12: "queen",
    13: "king",
    14: "ace",
}
_RANK_PLURAL = {
    2: "twos",
    3: "threes",
    4: "fours",
    5: "fives",
    6: "sixes",
    7: "sevens",
    8: "eights",
    9: "nines",
    10: "tens",
    11: "jacks",
    12: "queens",
    13: "kings",
    14: "aces",
}
_WHEEL = frozenset({14, 2, 3, 4, 5})
_RANK_TEXT = {
    2: "2",
    3: "3",
    4: "4",
    5: "5",
    6: "6",
    7: "7",
    8: "8",
    9: "9",
    10: "10",
    11: "J",
    12: "Q",
    13: "K",
    14: "A",
}
_SUIT_NAMES = {"s": "spade", "h": "heart", "d": "diamond", "c": "club"}


@dataclass(frozen=True)
class Draw:
    """A draw the player is waiting on, what it needs and its clean outs."""

    name: str
    outs: int
    needs: str

    @property
    def text(self) -> str:
        return f"{self.name} \u2014 needs {self.needs} ({self.outs} outs)"


@dataclass(frozen=True)
class HandRead:
    """The current made hand and any draws from the known cards."""

    made: str
    draws: tuple[Draw, ...] = ()

    def as_dict(self) -> dict[str, object]:
        return {
            "made": self.made,
            "draws": [
                {"name": draw.name, "outs": draw.outs, "needs": draw.needs}
                for draw in self.draws
            ],
        }


def _starting_hand(hole: Sequence[Card]) -> str:
    first, second = hole
    if first.rank == second.rank:
        return f"Pocket {_RANK_PLURAL[first.rank]}"
    high, low = sorted((first.rank, second.rank), reverse=True)
    suited = "suited" if first.suit == second.suit else "offsuit"
    return (
        f"{_RANK_SINGULAR[high].capitalize()}-{_RANK_SINGULAR[low].capitalize()} {suited}"
    )


def _made_hand(score: tuple[int, ...]) -> str:
    category = score[0]
    if category == STRAIGHT_FLUSH:
        if score[1] == 14:
            return "Royal flush"
        return f"Straight flush, {_RANK_SINGULAR[score[1]]} high"
    if category == FOUR_OF_A_KIND:
        return f"Four of a kind, {_RANK_PLURAL[score[1]]}"
    if category == FULL_HOUSE:
        return f"Full house, {_RANK_PLURAL[score[1]]} over {_RANK_PLURAL[score[2]]}"
    if category == FLUSH:
        return f"Flush, {_RANK_SINGULAR[score[1]]} high"
    if category == STRAIGHT:
        return f"Straight, {_RANK_SINGULAR[score[1]]} high"
    if category == THREE_OF_A_KIND:
        return f"Three of a kind, {_RANK_PLURAL[score[1]]}"
    if category == TWO_PAIR:
        return f"Two pair, {_RANK_PLURAL[score[1]]} and {_RANK_PLURAL[score[2]]}"
    if category == ONE_PAIR:
        return f"Pair of {_RANK_PLURAL[score[1]]}"
    if category == HIGH_CARD:
        return f"{_RANK_SINGULAR[score[1]].capitalize()} high"
    return "Unknown hand"


def _straight_windows(ranks: set[int]) -> list[frozenset[int]]:
    windows = []
    for high in range(14, 5, -1):
        window = frozenset(range(high - 4, high + 1))
        if window <= ranks:
            windows.append(window)
    if ranks >= _WHEEL:
        windows.append(_WHEEL)
    return windows


def _straight_draw_ranks(known: set[int], board: set[int]) -> list[int]:
    completing = []
    for rank in range(2, 15):
        if rank in known:
            continue
        ranks_with = known | {rank}
        if any(
            rank in window and not window <= (board | {rank})
            for window in _straight_windows(ranks_with)
        ):
            completing.append(rank)
    return completing


def _rank_needs(ranks: list[int]) -> str:
    parts = []
    for rank in sorted(ranks):
        text = _RANK_TEXT[rank]
        article = "an" if text in ("8", "A") else "a"
        parts.append(f"{article} {text}")
    if len(parts) == 1:
        return parts[0]
    return ", ".join(parts[:-1]) + " or " + parts[-1]


def _draws(
    hole: Sequence[Card], board: Sequence[Card], category: int
) -> tuple[Draw, ...]:
    draws: list[Draw] = []
    all_cards = [*hole, *board]

    if category < FLUSH:
        suit_counts = Counter(card.suit for card in all_cards)
        hole_suits = {card.suit for card in hole}
        for suit, count in suit_counts.items():
            if count == 4 and suit in hole_suits:
                draws.append(Draw("Flush draw", 9, f"another {_SUIT_NAMES[suit]}"))
                break

    if category < STRAIGHT:
        known_ranks = {card.rank for card in all_cards}
        board_ranks = {card.rank for card in board}
        completing = _straight_draw_ranks(known_ranks, board_ranks)
        if len(completing) == 2:
            draws.append(Draw("Open-ended straight draw", 8, _rank_needs(completing)))
        elif len(completing) == 1:
            draws.append(Draw("Gutshot straight draw", 4, _rank_needs(completing)))
        elif len(completing) > 2:
            draws.append(
                Draw("Straight draw", 4 * len(completing), _rank_needs(completing))
            )

    return tuple(draws)


def read_hand(hole: Sequence[Card | str], board: Sequence[Card | str] = ()) -> HandRead:
    """Describe the made hand and any draws from the known cards."""
    hole_items = list(hole)
    board_items = list(board)
    if len(hole_items) != 2:
        raise ValueError("hole cards must be exactly 2")
    if len(board_items) not in (0, 3, 4, 5):
        raise ValueError("the board needs 0, 3, 4 or 5 cards")
    all_cards = parse_cards([*hole_items, *board_items])
    hole_cards = all_cards[:2]
    board_cards = all_cards[2:]
    if not board_cards:
        return HandRead(made=_starting_hand(hole_cards))
    score = evaluate(all_cards)
    draws: tuple[Draw, ...] = ()
    if len(board_cards) in (3, 4):
        draws = _draws(hole_cards, board_cards, score[0])
    return HandRead(made=_made_hand(score), draws=draws)
