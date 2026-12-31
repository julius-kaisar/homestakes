import math

import pytest

from homestakes.cards import CardError
from homestakes.odds import (
    DEFAULT_TRIALS,
    EquityResult,
    OddsError,
    pot_odds,
    simulate_equity,
)


def test_board_royal_flush_splits_the_pot_between_everyone():
    board = ["As", "Ks", "Qs", "Js", "Ts"]

    heads_up = simulate_equity(["2c", "3d"], board, opponents=1, trials=1000, seed=1)
    three_way = simulate_equity(["2c", "3d"], board, opponents=2, trials=1000, seed=1)

    assert isinstance(heads_up, EquityResult)
    assert heads_up.win == 0
    assert heads_up.lose == 0
    assert heads_up.tie == 1000
    assert heads_up.equity == pytest.approx(0.5)
    assert heads_up.margin_of_error == pytest.approx(math.sqrt(0.25 / 1000))
    assert heads_up.street == "river"
    assert three_way.equity == pytest.approx(1 / 3)
    assert three_way.tie == 1000


def test_unbeatable_royal_flush_wins_every_trial():
    result = simulate_equity(
        ["As", "Ks"],
        ["Qs", "Js", "Ts", "2d", "3c"],
        opponents=1,
        trials=1000,
        seed=7,
    )

    assert result.win == 1000
    assert result.tie == 0
    assert result.lose == 0
    assert result.equity == 1.0
    assert result.margin_of_error == 0.0
    assert result.street == "river"


def test_preflop_aces_are_a_strong_favourite_heads_up():
    result = simulate_equity(["As", "Ah"], opponents=1, trials=3000, seed=42)

    assert result.street == "preflop"
    assert result.win + result.tie + result.lose == result.trials == 3000
    assert 0.80 <= result.equity <= 0.90
    expected_margin = math.sqrt(result.equity * (1 - result.equity) / 3000)
    assert result.margin_of_error == pytest.approx(expected_margin)


def test_more_opponents_reduce_equity():
    heads_up = simulate_equity(["As", "Ah"], opponents=1, trials=2000, seed=3)
    four_way = simulate_equity(["As", "Ah"], opponents=3, trials=2000, seed=3)

    assert four_way.equity < heads_up.equity


def test_same_seed_gives_same_result():
    first = simulate_equity(["Kd", "Qd"], ["Jd", "Td", "2c"], seed=11, trials=1000)
    second = simulate_equity(["Kd", "Qd"], ["Jd", "Td", "2c"], seed=11, trials=1000)
    other = simulate_equity(["Kd", "Qd"], ["Jd", "Td", "2c"], seed=12, trials=1000)

    assert first == second
    assert first != other


def test_streets_follow_board_length():
    flop = ["2c", "7d", "9h"]
    turn = [*flop, "Js"]
    river = [*turn, "3c"]

    assert simulate_equity(["As", "Kd"], [], trials=1000, seed=1).street == "preflop"
    assert simulate_equity(["As", "Kd"], flop, trials=1000, seed=1).street == "flop"
    assert simulate_equity(["As", "Kd"], turn, trials=1000, seed=1).street == "turn"
    assert simulate_equity(["As", "Kd"], river, trials=1000, seed=1).street == "river"


def test_default_trial_count_is_twenty_thousand():
    assert DEFAULT_TRIALS == 20_000


@pytest.mark.parametrize(
    ("hole", "message"),
    [(["As"], "exactly 2"), (["As", "Kd", "Qh"], "exactly 2")],
)
def test_hole_must_have_two_cards(hole, message):
    with pytest.raises(OddsError, match=message):
        simulate_equity(hole, trials=1000)


@pytest.mark.parametrize("board", [["As"], ["As", "Kd"], list("AsKdQhJc9s8d")])
def test_board_must_have_zero_three_four_or_five_cards(board):
    with pytest.raises(OddsError, match="0, 3, 4 or 5"):
        simulate_equity(["2c", "3d"], board, trials=1000)


def test_invalid_card_raises_card_error():
    with pytest.raises(CardError, match="is not a card"):
        simulate_equity(["As", "Zz"], trials=1000)
    with pytest.raises(CardError, match="is not a card"):
        simulate_equity(["As", "Kd"], ["2c", "7x", "9h"], trials=1000)


def test_duplicate_cards_are_rejected_across_hole_and_board():
    with pytest.raises(CardError, match="As appears more than once"):
        simulate_equity(["As", "As"], trials=1000)
    with pytest.raises(CardError, match="As appears more than once"):
        simulate_equity(["As", "Kd"], ["As", "7d", "9h"], trials=1000)


@pytest.mark.parametrize("opponents", [0, 10, -1])
def test_opponents_range(opponents):
    with pytest.raises(OddsError, match="between 1 and 9"):
        simulate_equity(["As", "Kd"], opponents=opponents, trials=1000)


@pytest.mark.parametrize("trials", [0, 999, 200_001])
def test_trials_range(trials):
    with pytest.raises(OddsError, match="between 1,000 and 200,000"):
        simulate_equity(["As", "Kd"], trials=trials)


def test_pot_odds_formula():
    result = pot_odds(150, 50, 0.25)

    assert result.required_equity == pytest.approx(0.25)
    assert result.pot_cents == 150
    assert result.call_cents == 50


def test_pot_odds_boundary_is_a_call():
    assert pot_odds(150, 50, 0.25).worth_calling
    assert pot_odds(150, 50, 0.2501).worth_calling
    assert not pot_odds(150, 50, 0.2499).worth_calling


def test_pot_odds_second_example():
    result = pot_odds(200, 50, 0.2)

    assert result.required_equity == pytest.approx(0.2)
    assert result.worth_calling


@pytest.mark.parametrize(
    ("pot", "call", "message"),
    [
        (0, 50, "pot must be more than zero"),
        (-100, 50, "pot must be more than zero"),
        (100, 0, "amount to call"),
        (100, -50, "amount to call"),
    ],
)
def test_pot_odds_rejects_non_positive_inputs(pot, call, message):
    with pytest.raises(OddsError, match=message):
        pot_odds(pot, call, 0.5)


@pytest.mark.parametrize("equity", [-0.1, 1.1])
def test_pot_odds_rejects_equity_outside_zero_to_one(equity):
    with pytest.raises(OddsError, match="between 0 and 1"):
        pot_odds(150, 50, equity)
