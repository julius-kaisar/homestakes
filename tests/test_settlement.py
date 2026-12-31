import pytest

from homestakes.services.games import create_game, seat_player
from homestakes.services.ledger import LedgerError, buy_in, cash_out
from homestakes.services.players import create_player
from homestakes.services.settlement import Payment, settle


def make_game(conn):
    return create_game(conn, "Settlement test")


def add_player(conn, game_id, name):
    player_id = create_player(conn, name)
    seat_player(conn, game_id, player_id)
    return player_id


def set_result(conn, game_id, player_id, net_cents, buy_in_cents=10000):
    """Record one buy-in and a cash-out that produces the requested net."""
    buy_in(conn, game_id, player_id, buy_in_cents)
    cash_out(conn, game_id, player_id, buy_in_cents + net_cents)


def test_loser_pays_winner(conn):
    game_id = make_game(conn)
    jordan = add_player(conn, game_id, "Jordan")
    mia = add_player(conn, game_id, "Mia")
    set_result(conn, game_id, jordan, 2500)
    set_result(conn, game_id, mia, -2500)

    settlement = settle(conn, game_id)

    assert settlement.balanced
    assert settlement.discrepancy_cents == 0
    assert settlement.payments == [
        Payment(
            from_player_id=mia,
            from_name="Mia",
            to_player_id=jordan,
            to_name="Jordan",
            amount_cents=2500,
        )
    ]


def test_one_winner_can_collect_from_several_losers(conn):
    game_id = make_game(conn)
    jordan = add_player(conn, game_id, "Jordan")
    mia = add_player(conn, game_id, "Mia")
    sam = add_player(conn, game_id, "Sam")
    set_result(conn, game_id, jordan, -6000)
    set_result(conn, game_id, mia, 7000)
    set_result(conn, game_id, sam, -1000)

    settlement = settle(conn, game_id)

    assert settlement.balanced
    assert [(p.from_name, p.to_name, p.amount_cents) for p in settlement.payments] == [
        ("Jordan", "Mia", 6000),
        ("Sam", "Mia", 1000),
    ]


def test_multiple_winners_and_losers(conn):
    game_id = make_game(conn)
    jordan = add_player(conn, game_id, "Jordan")
    mia = add_player(conn, game_id, "Mia")
    sam = add_player(conn, game_id, "Sam")
    alex = add_player(conn, game_id, "Alex")
    set_result(conn, game_id, jordan, 7000)
    set_result(conn, game_id, mia, 3000)
    set_result(conn, game_id, sam, -6000)
    set_result(conn, game_id, alex, -4000)

    settlement = settle(conn, game_id)

    assert [(p.from_name, p.to_name, p.amount_cents) for p in settlement.payments] == [
        ("Sam", "Jordan", 6000),
        ("Alex", "Jordan", 1000),
        ("Alex", "Mia", 3000),
    ]
    assert len(settlement.payments) == 3


def test_ties_are_broken_by_player_id(conn):
    game_id = make_game(conn)
    jordan = add_player(conn, game_id, "Jordan")
    mia = add_player(conn, game_id, "Mia")
    sam = add_player(conn, game_id, "Sam")
    alex = add_player(conn, game_id, "Alex")
    set_result(conn, game_id, jordan, 5000)
    set_result(conn, game_id, mia, 5000)
    set_result(conn, game_id, sam, -5000)
    set_result(conn, game_id, alex, -5000)

    settlement = settle(conn, game_id)

    assert [(p.from_name, p.to_name, p.amount_cents) for p in settlement.payments] == [
        ("Sam", "Jordan", 5000),
        ("Alex", "Mia", 5000),
    ]


def test_zero_net_players_are_ignored(conn):
    game_id = make_game(conn)
    jordan = add_player(conn, game_id, "Jordan")
    mia = add_player(conn, game_id, "Mia")
    even = add_player(conn, game_id, "Even")
    set_result(conn, game_id, jordan, 2500)
    set_result(conn, game_id, mia, -2500)
    set_result(conn, game_id, even, 0)

    settlement = settle(conn, game_id)

    assert len(settlement.payments) == 1
    assert all(
        p.from_player_id != even and p.to_player_id != even for p in settlement.payments
    )


def test_unbalanced_game_has_no_payments(conn):
    game_id = make_game(conn)
    jordan = add_player(conn, game_id, "Jordan")
    mia = add_player(conn, game_id, "Mia")
    set_result(conn, game_id, jordan, 2500)
    set_result(conn, game_id, mia, -1000)

    settlement = settle(conn, game_id)

    assert not settlement.balanced
    assert settlement.discrepancy_cents == 1500
    assert settlement.payments == []


def test_empty_game_settles_with_no_payments(conn):
    game_id = make_game(conn)

    settlement = settle(conn, game_id)

    assert settlement.balanced
    assert settlement.payments == []


def test_unknown_game_raises(conn):
    with pytest.raises(LedgerError, match="no game with id 99"):
        settle(conn, 99)


def test_settlement_fully_squares_every_player_with_few_payments(conn):
    game_id = make_game(conn)
    nets = [
        ("A", 7500),
        ("B", 2500),
        ("C", -1000),
        ("D", -4000),
        ("E", -5000),
    ]
    players = {name: add_player(conn, game_id, name) for name, _ in nets}
    for name, net in nets:
        set_result(conn, game_id, players[name], net)

    settlement = settle(conn, game_id)

    net_by_name = dict(nets)
    received = dict.fromkeys(net_by_name, 0)
    paid = dict.fromkeys(net_by_name, 0)
    for payment in settlement.payments:
        paid[payment.from_name] += payment.amount_cents
        received[payment.to_name] += payment.amount_cents

    for name, net in nets:
        assert received[name] - paid[name] == net
        assert paid[name] == max(0, -net)
    assert sum(p.amount_cents for p in settlement.payments) == sum(
        net for _, net in nets if net > 0
    )
    assert len(settlement.payments) <= len(nets) - 1
