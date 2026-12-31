import pytest

from homestakes.services.games import create_game, seat_player
from homestakes.services.ledger import (
    LedgerError,
    adjustment,
    buy_in,
    cash_out,
    delete_txn,
    format_money,
    game_summary,
    game_transactions,
    record,
)
from homestakes.services.players import create_player


@pytest.fixture
def game_id(conn):
    return create_game(conn, "Friday", default_buy_in_cents=5000)


def seat(conn, game_id, name, seat_number=None):
    player_id = create_player(conn, name)
    seat_player(conn, game_id, player_id, seat=seat_number)
    return player_id


def test_buy_in_rebuy_and_cash_out_summary(conn, game_id):
    alex = seat(conn, game_id, "Alex", 1)
    buy_in(conn, game_id, alex, 5000)
    buy_in(conn, game_id, alex, 5000)
    cash_out(conn, game_id, alex, 12500)

    summary = game_summary(conn, game_id)
    result = summary.results[0]

    assert result.player_id == alex
    assert result.buy_in_cents == 10000
    assert result.cash_out_cents == 12500
    assert result.adjustment_cents == 0
    assert result.net_cents == 2500
    assert summary.total_buy_in_cents == 10000
    assert summary.total_cash_out_cents == 12500
    assert summary.discrepancy_cents == 2500
    assert not summary.balanced
    assert "over" in summary.balance_message
    assert "25.00" in summary.balance_message


def test_balanced_books(conn, game_id):
    alex = seat(conn, game_id, "Alex")
    mia = seat(conn, game_id, "Mia")
    buy_in(conn, game_id, alex, 10000)
    buy_in(conn, game_id, mia, 10000)
    cash_out(conn, game_id, alex, 15000)
    cash_out(conn, game_id, mia, 5000)

    summary = game_summary(conn, game_id)

    assert summary.balanced
    assert summary.discrepancy_cents == 0
    assert summary.balance_message == "The table balances."
    assert {row.name: row.net_cents for row in summary.results} == {
        "Alex": 5000,
        "Mia": -5000,
    }


def test_short_table_is_reported(conn, game_id):
    alex = seat(conn, game_id, "Alex")
    buy_in(conn, game_id, alex, 10000)
    cash_out(conn, game_id, alex, 8500)

    summary = game_summary(conn, game_id)

    assert not summary.balanced
    assert summary.discrepancy_cents == -1500
    assert "short" in summary.balance_message
    assert "15.00" in summary.balance_message


def test_a_busted_player_can_cash_out_zero(conn, game_id):
    alex = seat(conn, game_id, "Alex")
    buy_in(conn, game_id, alex, 5000)
    cash_out(conn, game_id, alex, 0)

    summary = game_summary(conn, game_id)

    assert summary.results[0].net_cents == -5000
    assert summary.awaiting_cash_out == []


def test_adjustments_change_net_and_balance(conn, game_id):
    alex = seat(conn, game_id, "Alex")
    mia = seat(conn, game_id, "Mia")
    buy_in(conn, game_id, alex, 5000)
    buy_in(conn, game_id, mia, 5000)
    cash_out(conn, game_id, alex, 5000)
    cash_out(conn, game_id, mia, 5000)
    adjustment(conn, game_id, alex, -500)
    adjustment(conn, game_id, mia, 500)

    summary = game_summary(conn, game_id)

    assert summary.balanced
    assert summary.total_adjustment_cents == 0
    assert {row.name: row.net_cents for row in summary.results} == {
        "Alex": -500,
        "Mia": 500,
    }


def test_amounts_must_make_sense(conn, game_id):
    alex = seat(conn, game_id, "Alex")

    with pytest.raises(LedgerError, match="more than zero"):
        buy_in(conn, game_id, alex, 0)
    with pytest.raises(LedgerError, match="cannot be negative"):
        cash_out(conn, game_id, alex, -1)
    with pytest.raises(LedgerError, match="cannot be zero"):
        adjustment(conn, game_id, alex, 0)
    with pytest.raises(LedgerError, match="not one of"):
        record(conn, game_id, alex, "tip", 100)


def test_transactions_require_a_seated_player(conn, game_id):
    passerby = create_player(conn, "Passerby")

    with pytest.raises(LedgerError, match="not in this game"):
        buy_in(conn, game_id, passerby, 5000)


def test_transactions_require_an_editable_game(conn, game_id):
    alex = seat(conn, game_id, "Alex")

    with pytest.raises(LedgerError, match="no game with id 99"):
        buy_in(conn, 99, alex, 5000)

    with conn:
        conn.execute("UPDATE game SET status = 'closed' WHERE id = ?", (game_id,))
    with pytest.raises(LedgerError, match="closed"):
        buy_in(conn, game_id, alex, 5000)

    with conn:
        conn.execute(
            "UPDATE game SET status = 'live', voided = 1 WHERE id = ?", (game_id,)
        )
    with pytest.raises(LedgerError, match="voided"):
        buy_in(conn, game_id, alex, 5000)


def test_note_is_trimmed(conn, game_id):
    alex = seat(conn, game_id, "Alex")
    txn_id = buy_in(conn, game_id, alex, 5000, note="  second bullet  ")

    txn = conn.execute("SELECT * FROM txn WHERE id = ?", (txn_id,)).fetchone()

    assert txn["note"] == "second bullet"


def test_delete_transaction(conn, game_id):
    alex = seat(conn, game_id, "Alex")
    txn_id = buy_in(conn, game_id, alex, 5000)

    delete_txn(conn, txn_id)

    assert game_transactions(conn, game_id) == []
    with pytest.raises(LedgerError, match="no transaction with id"):
        delete_txn(conn, txn_id)


def test_delete_transaction_blocked_in_closed_or_voided_game(conn, game_id):
    alex = seat(conn, game_id, "Alex")
    txn_id = buy_in(conn, game_id, alex, 5000)
    with conn:
        conn.execute("UPDATE game SET status = 'closed' WHERE id = ?", (game_id,))

    with pytest.raises(LedgerError, match="closed"):
        delete_txn(conn, txn_id)

    with conn:
        conn.execute(
            "UPDATE game SET status = 'live', voided = 1 WHERE id = ?", (game_id,)
        )
    with pytest.raises(LedgerError, match="voided"):
        delete_txn(conn, txn_id)


def test_game_transactions_include_player_name_in_order(conn, game_id):
    alex = seat(conn, game_id, "Alex")
    mia = seat(conn, game_id, "Mia")
    first = buy_in(conn, game_id, alex, 5000)
    second = cash_out(conn, game_id, mia, 2500)

    rows = game_transactions(conn, game_id)

    assert [row["id"] for row in rows] == [first, second]
    assert [row["player_name"] for row in rows] == ["Alex", "Mia"]


def test_summary_includes_seated_players_without_transactions(conn, game_id):
    alex = seat(conn, game_id, "Alex", 1)
    mia = seat(conn, game_id, "Mia", 2)
    buy_in(conn, game_id, alex, 5000)

    summary = game_summary(conn, game_id)

    assert [row.name for row in summary.results] == ["Alex", "Mia"]
    assert summary.results[1].buy_in_cents == 0
    assert summary.results[1].net_cents == 0
    assert summary.awaiting_cash_out == ["Alex", "Mia"]
    assert mia in {row.player_id for row in summary.results}


def test_awaiting_cash_out_ignores_players_who_cashed_out(conn, game_id):
    alex = seat(conn, game_id, "Alex")
    mia = seat(conn, game_id, "Mia")
    buy_in(conn, game_id, alex, 5000)
    buy_in(conn, game_id, mia, 5000)
    cash_out(conn, game_id, alex, 0)

    summary = game_summary(conn, game_id)

    assert summary.awaiting_cash_out == ["Mia"]


def test_summary_results_order_by_seat_then_name(conn, game_id):
    seat(conn, game_id, "Seated", 1)
    seat(conn, game_id, "Other", 2)
    seat(conn, game_id, "No Seat")
    seat(conn, game_id, "Second Seat", 1)

    summary = game_summary(conn, game_id)

    assert [row.name for row in summary.results] == [
        "Seated",
        "Second Seat",
        "Other",
        "No Seat",
    ]


def test_format_money():
    assert format_money(0) == "$0.00"
    assert format_money(123456) == "$1,234.56"
    assert format_money(-1500) == "-$15.00"
