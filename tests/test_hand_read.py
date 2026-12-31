import pytest

from homestakes.hand_read import Draw, HandRead, read_hand


@pytest.mark.parametrize(
    ("hole", "made"),
    [
        (["As", "Ah"], "Pocket aces"),
        (["As", "Ks"], "Ace-King suited"),
        (["Kd", "Qc"], "King-Queen offsuit"),
        (["10c", "Jc"], "Jack-Ten suited"),
    ],
)
def test_reads_preflop_starting_hands(hole, made):
    hand = read_hand(hole)

    assert hand == HandRead(made=made)


@pytest.mark.parametrize(
    ("hole", "board", "made"),
    [
        (["As", "Kd"], ["Qc", "7h", "2s"], "Ace high"),
        (["As", "Ad"], ["Qc", "7h", "2s"], "Pair of aces"),
        (["As", "Kd"], ["Qc", "Qh", "2s"], "Pair of queens"),
        (["As", "Kd"], ["Ac", "Kh", "2s"], "Two pair, aces and kings"),
        (["As", "Ad"], ["Ac", "Kh", "2s"], "Three of a kind, aces"),
        (["9c", "Td"], ["Jh", "Qs", "Kc"], "Straight, king high"),
        (["Ac", "2d"], ["3h", "4s", "5c"], "Straight, five high"),
        (["Ah", "Kh"], ["Qh", "7h", "2h"], "Flush, ace high"),
        (["As", "Ad"], ["Ac", "Kh", "Kd"], "Full house, aces over kings"),
        (["9s", "9d"], ["9c", "9h", "Kd"], "Four of a kind, nines"),
        (["6s", "6d"], ["6c", "6h", "Kd"], "Four of a kind, sixes"),
        (["9h", "Th"], ["Jh", "Qh", "Kh"], "Straight flush, king high"),
        (["Ah", "Kh"], ["Qh", "Jh", "Th"], "Royal flush"),
    ],
)
def test_reads_made_hands(hole, board, made):
    hand = read_hand(hole, board)

    assert hand.made == made


def test_reads_flush_draw():
    hand = read_hand(["Ah", "Kh"], ["Qh", "7h", "2c"])

    assert hand.made == "Ace high"
    assert hand.draws == (Draw("Flush draw", 9, "another heart"),)


def test_reads_open_ended_straight_draw():
    hand = read_hand(["9c", "Td"], ["Jh", "Qs", "2c"])

    assert hand.made == "Queen high"
    assert hand.draws == (Draw("Open-ended straight draw", 8, "an 8 or a K"),)


def test_reads_gutshot_straight_draw():
    hand = read_hand(["6c", "9d"], ["5s", "7h", "Kc"])

    assert hand.made == "King high"
    assert hand.draws == (Draw("Gutshot straight draw", 4, "an 8"),)


def test_draw_text_spells_out_what_is_needed():
    draw = Draw("Gutshot straight draw", 4, "an 8")

    assert draw.text == "Gutshot straight draw \u2014 needs an 8 (4 outs)"


def test_draw_needs_multiple_ranks_in_order():
    hand = read_hand(["5c", "6d"], ["7s", "8h", "Kc"])

    assert hand.draws == (Draw("Open-ended straight draw", 8, "a 4 or a 9"),)


def test_draw_needs_ace_uses_an():
    hand = read_hand(["Kc", "Qd"], ["Js", "Th", "2c"])

    assert hand.draws == (Draw("Open-ended straight draw", 8, "a 9 or an A"),)


def test_reads_flush_draw_and_open_ended_straight_draw():
    hand = read_hand(["6h", "7h"], ["8h", "9h", "2c"])

    assert hand.made == "Nine high"
    assert hand.draws == (
        Draw("Flush draw", 9, "another heart"),
        Draw("Open-ended straight draw", 8, "a 5 or a 10"),
    )


def test_reads_turn_draws():
    hand = read_hand(["6h", "7h"], ["8h", "9h", "2c", "Ks"])

    assert hand.made == "King high"
    assert hand.draws == (
        Draw("Flush draw", 9, "another heart"),
        Draw("Open-ended straight draw", 8, "a 5 or a 10"),
    )


def test_no_draws_on_the_river():
    hand = read_hand(["6h", "7h"], ["8h", "9h", "2c", "Ks", "Qc"])

    assert hand.made == "King high"
    assert hand.draws == ()


def test_board_only_flush_draw_is_not_a_hero_draw():
    hand = read_hand(["2c", "Kd"], ["5h", "6h", "7h", "Qh"])

    assert hand.made == "King high"
    assert hand.draws == ()


def test_board_only_straight_draw_is_not_a_hero_draw():
    hand = read_hand(["Ac", "Kd"], ["5h", "6c", "7d", "8s"])

    assert hand.made == "Ace high"
    assert hand.draws == ()


def test_pair_with_flush_draw():
    hand = read_hand(["9h", "8h"], ["9c", "2h", "7h"])

    assert hand.made == "Pair of nines"
    assert hand.draws == (Draw("Flush draw", 9, "another heart"),)


def test_made_flush_has_no_draws():
    hand = read_hand(["Ah", "Kh"], ["Qh", "7h", "2h"])

    assert hand.made == "Flush, ace high"
    assert hand.draws == ()


def test_hand_read_as_dict():
    hand = read_hand(["6h", "7h"], ["8h", "9h", "2c"])

    assert hand.as_dict() == {
        "made": "Nine high",
        "draws": [
            {"name": "Flush draw", "outs": 9, "needs": "another heart"},
            {
                "name": "Open-ended straight draw",
                "outs": 8,
                "needs": "a 5 or a 10",
            },
        ],
    }


@pytest.mark.parametrize(
    ("hole", "board", "fragment"),
    [
        (["As"], [], "exactly 2"),
        (["As", "Kd"], ["2c"], "0, 3, 4 or 5"),
        (["As", "Kd"], ["As", "7d", "9h"], "appears more than once"),
        (["As", "Zz"], [], "is not a card"),
    ],
)
def test_rejects_invalid_cards(hole, board, fragment):
    with pytest.raises(ValueError, match=fragment):
        read_hand(hole, board)
