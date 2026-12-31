import pytest

from homestakes.services.games import (
    GameError,
    create_game,
    get_game,
    list_seats,
    seat_player,
)
from homestakes.services.ledger import (
    LedgerError,
    buy_in,
    cash_out,
    delete_txn,
    game_summary,
)
from homestakes.services.lifecycle import (
    close_game,
    delete_game,
    reopen_game,
    restore_game,
    void_game,
)
from homestakes.services.players import create_player


@pytest.fixture
def game_id(conn):
    return create_game(conn, "Lifecycle test")


def add_player(conn, game_id, name):
    player_id = create_player(conn, name)
    seat_player(conn, game_id, player_id)
    return player_id


def balance(conn, game_id):
    alex = add_player(conn, game_id, "Alex")
    mia = add_player(conn, game_id, "Mia")
    buy_in(conn, game_id, alex, 5000)
    buy_in(conn, game_id, mia, 5000)
    cash_out(conn, game_id, alex, 7000)
    cash_out(conn, game_id, mia, 3000)


def test_close_a_balanced_game(conn, game_id):
    balance(conn, game_id)

    close_game(conn, game_id)

    game = get_game(conn, game_id)
    assert game["status"] == "closed"
    assert game["ended_at"] is not None


def test_close_unbalanced_game_is_refused_unless_forced(conn, game_id):
    alex = add_player(conn, game_id, "Alex")
    buy_in(conn, game_id, alex, 5000)
    cash_out(conn, game_id, alex, 4000)

    with pytest.raises(GameError, match="short"):
        close_game(conn, game_id)
    assert get_game(conn, game_id)["status"] == "live"

    close_game(conn, game_id, force=True)
    assert get_game(conn, game_id)["status"] == "closed"


def test_cannot_close_twice(conn, game_id):
    close_game(conn, game_id)

    with pytest.raises(GameError, match="already closed"):
        close_game(conn, game_id)


def test_reopen_clears_closed_state(conn, game_id):
    balance(conn, game_id)
    close_game(conn, game_id)

    reopen_game(conn, game_id)

    game = get_game(conn, game_id)
    assert game["status"] == "live"
    assert game["ended_at"] is None


def test_voided_game_cannot_be_closed_or_reopened(conn, game_id):
    void_game(conn, game_id, "entered by mistake")

    with pytest.raises(GameError, match="voided"):
        close_game(conn, game_id)
    with pytest.raises(GameError, match="voided"):
        reopen_game(conn, game_id)


def test_void_keeps_rows_and_blocks_edits(conn, game_id):
    alex = add_player(conn, game_id, "Alex")
    txn_id = buy_in(conn, game_id, alex, 5000)

    void_game(conn, game_id, "  duplicate night  ")

    game = get_game(conn, game_id)
    assert game["voided"] == 1
    assert game["void_reason"] == "duplicate night"
    assert len(list_seats(conn, game_id)) == 1
    assert conn.execute("SELECT COUNT(*) FROM txn").fetchone()[0] == 1

    with pytest.raises(LedgerError, match="voided"):
        buy_in(conn, game_id, alex, 5000)
    with pytest.raises(LedgerError, match="voided"):
        cash_out(conn, game_id, alex, 5000)
    with pytest.raises(GameError, match="voided"):
        seat_player(conn, game_id, alex)
    with pytest.raises(LedgerError, match="voided"):
        delete_txn(conn, txn_id)


def test_restore_makes_game_editable_again(conn, game_id):
    balance(conn, game_id)
    close_game(conn, game_id)
    void_game(conn, game_id)

    restore_game(conn, game_id)
    reopen_game(conn, game_id)

    game = get_game(conn, game_id)
    assert game["voided"] == 0
    assert game["void_reason"] == ""
    assert game["status"] == "live"
    alex = next(row["id"] for row in list_seats(conn, game_id) if row["name"] == "Alex")
    buy_in(conn, game_id, alex, 1000)


def test_delete_game_removes_seats_and_transactions(conn, game_id):
    alex = add_player(conn, game_id, "Alex")
    buy_in(conn, game_id, alex, 5000)

    delete_game(conn, game_id)

    assert conn.execute("SELECT COUNT(*) FROM game").fetchone()[0] == 0
    assert conn.execute("SELECT COUNT(*) FROM game_player").fetchone()[0] == 0
    assert conn.execute("SELECT COUNT(*) FROM txn").fetchone()[0] == 0
    assert conn.execute("SELECT COUNT(*) FROM player").fetchone()[0] == 1


def test_unknown_game_lifecycle_operations_raise(conn):
    with pytest.raises(GameError, match="no game with id 99"):
        close_game(conn, 99)
    with pytest.raises(GameError, match="no game with id 99"):
        reopen_game(conn, 99)
    with pytest.raises(GameError, match="no game with id 99"):
        void_game(conn, 99)
    with pytest.raises(GameError, match="no game with id 99"):
        restore_game(conn, 99)
    with pytest.raises(GameError, match="no game with id 99"):
        delete_game(conn, 99)


def test_closed_game_is_read_only(conn, game_id):
    balance(conn, game_id)
    close_game(conn, game_id)
    summary = game_summary(conn, game_id)

    assert summary.balanced
    alex = summary.results[0].player_id
    with pytest.raises(LedgerError, match="closed"):
        buy_in(conn, game_id, alex, 1000)
    with pytest.raises(GameError, match="closed"):
        seat_player(conn, game_id, alex)
