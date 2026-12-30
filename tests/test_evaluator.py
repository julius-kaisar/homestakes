import random
from itertools import combinations

import pytest

from homestakes.cards import (
    Card,
    CardError,
    full_deck,
    parse_card,
    parse_card_text,
    parse_cards,
    remaining_deck,
)
from homestakes.evaluator import (
    CATEGORY_NAMES,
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
    hand_category,
)


def cards(*codes: str) -> list[str]:
    return list(codes)


# --- Card parsing ----------------------------------------------------------


def test_parse_card_normalises_rank_and_suit():
    assert parse_card("As") == Card(14, "s")
    assert parse_card("as") == Card(14, "s")
    assert parse_card(" 10C ") == Card(10, "c")
    assert parse_card("td") == Card(10, "d")
    assert parse_card("2h").code == "2h"
    assert parse_card("10s").code == "Ts"


@pytest.mark.parametrize("text", ["", "A", "1s", "Ax", "Asx", "10", "10x", "s"])
def test_invalid_cards_are_rejected(text):
    with pytest.raises(CardError, match="is not a card"):
        parse_card(text)


def test_parse_cards_rejects_duplicates_even_with_case_and_ten_aliases():
    with pytest.raises(CardError, match="As appears more than once"):
        parse_cards(["As", "aS"])
    with pytest.raises(CardError, match="Tc appears more than once"):
        parse_cards(["Tc", "10c"])


def test_parse_card_text_splits_on_spaces_commas_and_newlines():
    parsed = parse_card_text("As, Kd\n 10h  2c")
    assert [card.code for card in parsed] == ["As", "Kd", "Th", "2c"]
    assert parse_card_text("   ") == []


def test_full_deck_has_52_unique_cards():
    deck = full_deck()
    assert len(deck) == 52
    assert len(set(deck)) == 52
    assert {card.suit for card in deck} == set("shdc")
    assert {card.rank for card in deck} == set(range(2, 15))


def test_remaining_deck_excludes_known_cards():
    known = parse_card_text("As Kd Qh")
    remaining = remaining_deck(known)
    assert len(remaining) == 49
    assert not set(known) & set(remaining)


# --- Hand categories -------------------------------------------------------


def test_every_category_is_detected():
    cases = [
        (cards("9s", "8s", "7s", "6s", "5s"), (STRAIGHT_FLUSH, 9)),
        (cards("Ah", "Ad", "Ac", "As", "Kd"), (FOUR_OF_A_KIND, 14, 13)),
        (cards("Kh", "Kd", "Kc", "2s", "2d"), (FULL_HOUSE, 13, 2)),
        (cards("Ah", "Kh", "9h", "5h", "2h"), (FLUSH, 14, 13, 9, 5, 2)),
        (cards("9c", "8d", "7h", "6s", "5c"), (STRAIGHT, 9)),
        (cards("Qh", "Qd", "Qc", "7s", "2d"), (THREE_OF_A_KIND, 12, 7, 2)),
        (cards("Js", "Jd", "4c", "4d", "As"), (TWO_PAIR, 11, 4, 14)),
        (cards("Ts", "Td", "Ah", "5c", "2s"), (ONE_PAIR, 10, 14, 5, 2)),
        (cards("As", "Kd", "9h", "5c", "3s"), (HIGH_CARD, 14, 13, 9, 5, 3)),
    ]
    for hand, expected in cases:
        assert evaluate(hand) == expected
        assert hand_category(expected) == CATEGORY_NAMES[expected[0]]


def test_category_strength_order():
    hands = [
        cards("As", "Kd", "9h", "5c", "3s"),
        cards("Ts", "Td", "Ah", "5c", "2s"),
        cards("Js", "Jd", "4c", "4d", "As"),
        cards("Qh", "Qd", "Qc", "7s", "2d"),
        cards("9c", "8d", "7h", "6s", "5c"),
        cards("Ah", "Kh", "9h", "5h", "2h"),
        cards("Kh", "Kd", "Kc", "2s", "2d"),
        cards("Ah", "Ad", "Ac", "As", "Kd"),
        cards("9s", "8s", "7s", "6s", "5s"),
    ]
    scores = [evaluate(hand) for hand in hands]
    assert [score[0] for score in scores] == list(range(9))
    assert scores == sorted(scores)


def test_wheel_is_five_high_straight_and_lower_than_six_high():
    wheel = evaluate(cards("As", "2d", "3c", "4h", "5s"))
    six_high = evaluate(cards("2c", "3d", "4h", "5s", "6c"))

    assert wheel == (STRAIGHT, 5)
    assert six_high == (STRAIGHT, 6)
    assert wheel < six_high


def test_wheel_straight_flush_is_five_high():
    wheel_flush = evaluate(cards("Ah", "2h", "3h", "4h", "5h"))
    six_high_flush = evaluate(cards("2h", "3h", "4h", "5h", "6h"))

    assert wheel_flush == (STRAIGHT_FLUSH, 5)
    assert six_high_flush == (STRAIGHT_FLUSH, 6)
    assert wheel_flush < six_high_flush


def test_ace_high_straight_beats_king_high():
    ace_high = evaluate(cards("Ts", "Jd", "Qh", "Kc", "As"))
    king_high = evaluate(cards("9s", "Td", "Jh", "Qc", "Ks"))

    assert ace_high == (STRAIGHT, 14)
    assert ace_high > king_high


# --- Kickers and tie-breaks ------------------------------------------------


def test_high_card_kickers_decide():
    better = evaluate(cards("As", "Kd", "Qh", "Jc", "9s"))
    worse = evaluate(cards("As", "Kd", "Qh", "Jc", "8s"))

    assert better > worse


def test_pair_kickers_decide():
    better = evaluate(cards("As", "Ad", "Kh", "Qc", "Js"))
    worse = evaluate(cards("Ah", "Ac", "Kd", "Qs", "Tc"))

    assert better > worse


def test_pair_rank_beats_kickers():
    aces = evaluate(cards("As", "Ad", "5h", "3c", "2s"))
    kings = evaluate(cards("Ks", "Kd", "Qh", "Jc", "Ts"))

    assert aces > kings


def test_two_pair_kicker_decides():
    better = evaluate(cards("Js", "Jd", "4c", "4d", "As"))
    worse = evaluate(cards("Jh", "Jc", "4h", "4s", "Kd"))

    assert better > worse


def test_full_house_compares_trips_before_pair():
    aces_full = evaluate(cards("As", "Ad", "Ac", "2s", "2d"))
    kings_full_of_aces = evaluate(cards("Ks", "Kd", "Kc", "As", "Ad"))

    assert aces_full > kings_full_of_aces


def test_quads_kicker_decides():
    better = evaluate(cards("7s", "7d", "7c", "7h", "As"))
    worse = evaluate(cards("7s", "7d", "7c", "7h", "Kd"))

    assert better > worse


def test_flush_compares_cards_in_order():
    better = evaluate(cards("As", "Qs", "9s", "5s", "2s"))
    worse = evaluate(cards("As", "Js", "9s", "5s", "2s"))

    assert better > worse


def test_identical_scores_are_ties():
    first = evaluate(cards("As", "Kd", "Qh", "Jc", "9s"))
    second = evaluate(cards("Ah", "Ks", "Qd", "Jc", "9h"))

    assert first == second


# --- Best five of six or seven ---------------------------------------------


def test_seven_cards_pick_the_best_five():
    # Trips and a flush are both present; the flush wins.
    score = evaluate(cards("Ah", "Kh", "Qh", "Jh", "2h", "2s", "2d"))

    assert score == (FLUSH, 14, 13, 12, 11, 2)


def test_seven_cards_find_straight_flush():
    score = evaluate(cards("5h", "6h", "7h", "8h", "9h", "2c", "2d"))

    assert score == (STRAIGHT_FLUSH, 9)


def test_seven_cards_can_use_the_wheel():
    score = evaluate(cards("As", "2d", "3c", "4h", "5s", "Kh", "Kd"))

    assert score == (STRAIGHT, 5)


def test_six_cards_full_house_from_two_trips_picks_higher_trips():
    score = evaluate(cards("Qh", "Qd", "Qc", "9s", "9d", "9c"))

    assert score == (FULL_HOUSE, 12, 9)


def test_three_pairs_uses_highest_kicker_from_third_pair():
    score = evaluate(cards("As", "Ad", "Ks", "Kd", "Qs", "Qd", "2c"))

    assert score == (TWO_PAIR, 14, 13, 12)


def test_evaluate_rejects_wrong_card_counts_and_duplicates():
    with pytest.raises(ValueError, match="5 to 7 cards"):
        evaluate(cards("As", "Kd", "Qh", "Jc"))
    with pytest.raises(ValueError, match="5 to 7 cards"):
        evaluate(cards("As", "Kd", "Qh", "Jc", "9s", "8d", "7h", "6c"))
    with pytest.raises(CardError, match="appears more than once"):
        evaluate(cards("As", "As", "Qh", "Jc", "9s"))


def test_seven_card_evaluator_matches_brute_force_best_five():
    rng = random.Random(20261230)
    deck = list(full_deck())
    for _ in range(150):
        hand = rng.sample(deck, 7)
        brute = max(evaluate(list(combo)) for combo in combinations(hand, 5))
        assert evaluate(hand) == brute
