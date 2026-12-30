"""Exact Texas Hold'em hand evaluation for 5 to 7 cards."""

from __future__ import annotations

from collections import Counter
from collections.abc import Sequence

from homestakes.cards import Card, parse_cards

HIGH_CARD = 0
ONE_PAIR = 1
TWO_PAIR = 2
THREE_OF_A_KIND = 3
STRAIGHT = 4
FLUSH = 5
FULL_HOUSE = 6
FOUR_OF_A_KIND = 7
STRAIGHT_FLUSH = 8

CATEGORY_NAMES = (
    "High card",
    "One pair",
    "Two pair",
    "Three of a kind",
    "Straight",
    "Flush",
    "Full house",
    "Four of a kind",
    "Straight flush",
)

_WHEEL = sum(1 << (rank - 2) for rank in (14, 2, 3, 4, 5))


def _rank_mask(ranks: Sequence[int]) -> int:
    mask = 0
    for rank in ranks:
        mask |= 1 << (rank - 2)
    return mask


def _straight_high(mask: int) -> int:
    """Return the highest straight in a rank bitmask, or 0 when none exists."""
    for high in range(14, 5, -1):
        window = 0
        for rank in range(high - 4, high + 1):
            window |= 1 << (rank - 2)
        if mask & window == window:
            return high
    if mask & _WHEEL == _WHEEL:
        return 5
    return 0


def hand_category(score: tuple[int, ...]) -> str:
    """Return the readable category name for a score tuple."""
    return CATEGORY_NAMES[score[0]]


def evaluate(cards: Sequence[Card | str]) -> tuple[int, ...]:
    """Score 5 to 7 cards; higher tuples beat lower tuples.

    The first element is the category (see ``CATEGORY_NAMES``) and the rest
    are tie-breaking ranks, most significant first. Equal tuples are ties.
    """
    hand = parse_cards(cards)
    if not 5 <= len(hand) <= 7:
        raise ValueError("a hand needs 5 to 7 cards")
    return score_cards(hand)


def score_cards(hand: Sequence[Card]) -> tuple[int, ...]:
    """Score 5 to 7 already-validated, distinct cards (fast path)."""
    ranks = [card.rank for card in hand]
    counts = Counter(ranks)
    # Groups ordered by count, then rank: the strongest groups come first.
    groups = sorted(counts.items(), key=lambda item: (item[1], item[0]), reverse=True)

    suit_counts = Counter(card.suit for card in hand)
    flush_suit = next((suit for suit, n in suit_counts.items() if n >= 5), None)
    suited_ranks: list[int] = []
    if flush_suit is not None:
        suited_ranks = sorted(
            (card.rank for card in hand if card.suit == flush_suit), reverse=True
        )
        flush_straight = _straight_high(_rank_mask(suited_ranks))
        if flush_straight:
            return (STRAIGHT_FLUSH, flush_straight)

    top_rank, top_count = groups[0]

    if top_count == 4:
        kicker = max(rank for rank in counts if rank != top_rank)
        return (FOUR_OF_A_KIND, top_rank, kicker)

    if top_count == 3 and len(groups) > 1 and groups[1][1] >= 2:
        return (FULL_HOUSE, top_rank, groups[1][0])

    if flush_suit is not None:
        return (FLUSH, *suited_ranks[:5])

    straight_high = _straight_high(_rank_mask(ranks))
    if straight_high:
        return (STRAIGHT, straight_high)

    if top_count == 3:
        kickers = sorted((rank for rank in counts if rank != top_rank), reverse=True)[:2]
        return (THREE_OF_A_KIND, top_rank, *kickers)

    if top_count == 2 and len(groups) > 1 and groups[1][1] == 2:
        pairs = sorted((rank for rank, n in counts.items() if n >= 2), reverse=True)
        pair_high, pair_low = pairs[0], pairs[1]
        kicker = max(rank for rank in counts if rank not in (pair_high, pair_low))
        return (TWO_PAIR, pair_high, pair_low, kicker)

    if top_count == 2:
        kickers = sorted((rank for rank in counts if rank != top_rank), reverse=True)[:3]
        return (ONE_PAIR, top_rank, *kickers)

    high = sorted(ranks, reverse=True)[:5]
    return (HIGH_CARD, *high)
