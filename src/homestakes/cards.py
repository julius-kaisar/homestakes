"""Playing cards: parsing, normalisation and the 52-card deck."""

from __future__ import annotations

import re
from collections.abc import Iterable
from typing import NamedTuple

RANK_CHARS = "23456789TJQKA"
SUITS = "shdc"
_CARD_SPLIT = re.compile(r"[\s,]+")


class CardError(ValueError):
    """Raised when card text is invalid."""


class Card(NamedTuple):
    rank: int
    suit: str

    @property
    def code(self) -> str:
        """Canonical short form such as 'Ah' or 'Tc'."""
        return f"{RANK_CHARS[self.rank - 2]}{self.suit}"

    def __str__(self) -> str:
        return self.code


def parse_card(text: str) -> Card:
    """Parse one card. Accepts 'As', 'as', '10c' or 'tc'."""
    raw = text.strip()
    if len(raw) < 2:
        raise CardError(f"{text.strip()!r} is not a card like As or Td")
    if raw[:2] == "10":
        rank_char, suit_text = "T", raw[2:]
    else:
        rank_char, suit_text = raw[0].upper(), raw[1:]
    suit = suit_text.lower()
    if len(suit) != 1 or rank_char not in RANK_CHARS or suit not in SUITS:
        raise CardError(f"{text.strip()!r} is not a card like As or Td")
    return Card(RANK_CHARS.index(rank_char) + 2, suit)


def parse_cards(items: Iterable[Card | str]) -> list[Card]:
    """Parse cards and reject duplicates."""
    cards = [item if isinstance(item, Card) else parse_card(item) for item in items]
    seen: set[Card] = set()
    for card in cards:
        if card in seen:
            raise CardError(f"{card} appears more than once")
        seen.add(card)
    return cards


def parse_card_text(text: str) -> list[Card]:
    """Parse a whitespace- or comma-separated list of cards."""
    return parse_cards(token for token in _CARD_SPLIT.split(text.strip()) if token)


def full_deck() -> tuple[Card, ...]:
    """Return the standard 52-card deck in a stable order."""
    return tuple(Card(rank, suit) for rank in range(2, 15) for suit in SUITS)


def remaining_deck(known: Iterable[Card]) -> list[Card]:
    """Return the cards not present in ``known``."""
    used = set(known)
    return [card for card in full_deck() if card not in used]
