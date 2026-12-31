import pytest

from homestakes.services.games import create_game, seat_player
from homestakes.services.ledger import adjustment, buy_in, cash_out
from homestakes.services.lifecycle import close_game, void_game
from homestakes.services.players import PlayerError, create_player
from homestakes.services.stats import all_player_stats, player_stats


def add_player(conn, game_id, name):
    row = conn.execute("SELECT id FROM player WHERE name = ?", (name,)).fetchone()
    player_id = row["id"] if row else create_player(conn, name)
    seat_player(conn, game_id, player_id)
    return player_id


def closed_balanced_game(conn, alex_net, mia_net):
    game_id = create_game(conn, "Game")
    alex = add_player(conn, game_id, "Alex")
    mia = add_player(conn, game_id, "Mia")
    for player_id, net in ((alex, alex_net), (mia, mia_net)):
        buy_in(conn, game_id, player_id, 10000)
        cash_out(conn, game_id, player_id, 10000 + net)
    close_game(conn, game_id)
    return game_id


def test_no_players_means_no_stats(conn):
    assert all_player_stats(conn) == []


def test_players_without_games_have_zero_stats(conn):
    create_player(conn, "Alex")

    stats = all_player_stats(conn)

    assert len(stats) == 1
    assert stats[0].games_played == 0
    assert stats[0].net_cents == 0
    assert stats[0].best_game_cents == 0
    assert stats[0].worst_game_cents == 0
    assert stats[0].wins == 0
    assert stats[0].win_rate == 0.0


def test_stats_aggregate_closed_games(conn):
    closed_balanced_game(conn, 5000, -5000)
    closed_balanced_game(conn, -2000, 2000)

    by_name = {row.name: row for row in all_player_stats(conn)}

    alex = by_name["Alex"]
    assert alex.games_played == 2
    assert alex.net_cents == 3000
    assert alex.best_game_cents == 5000
    assert alex.worst_game_cents == -2000
    assert alex.wins == 1
    assert alex.win_rate == 0.5

    mia = by_name["Mia"]
    assert mia.games_played == 2
    assert mia.net_cents == -3000
    assert mia.best_game_cents == 2000
    assert mia.worst_game_cents == -5000
    assert mia.wins == 1
    assert mia.win_rate == 0.5


def test_live_games_are_excluded(conn):
    game_id = create_game(conn, "Live")
    alex = add_player(conn, game_id, "Alex")
    mia = add_player(conn, game_id, "Mia")
    buy_in(conn, game_id, alex, 5000)
    buy_in(conn, game_id, mia, 5000)
    cash_out(conn, game_id, alex, 8000)
    cash_out(conn, game_id, mia, 2000)

    assert all_player_stats(conn)[0].games_played == 0


def test_voided_games_are_excluded(conn):
    game_id = closed_balanced_game(conn, 5000, -5000)
    void_game(conn, game_id)

    stats = all_player_stats(conn)

    assert all(row.games_played == 0 for row in stats)
    assert all(row.net_cents == 0 for row in stats)


def test_adjustments_count_towards_stats(conn):
    game_id = create_game(conn, "Adjusted")
    alex = add_player(conn, game_id, "Alex")
    mia = add_player(conn, game_id, "Mia")
    buy_in(conn, game_id, alex, 5000)
    buy_in(conn, game_id, mia, 5000)
    cash_out(conn, game_id, alex, 5000)
    cash_out(conn, game_id, mia, 5000)
    adjustment(conn, game_id, alex, 300)
    adjustment(conn, game_id, mia, -300)
    close_game(conn, game_id)

    by_name = {row.name: row for row in all_player_stats(conn)}

    assert by_name["Alex"].net_cents == 300
    assert by_name["Mia"].net_cents == -300


def test_closed_game_with_no_transactions_does_not_count(conn):
    game_id = create_game(conn, "Empty")
    add_player(conn, game_id, "Alex")
    close_game(conn, game_id)

    assert all_player_stats(conn)[0].games_played == 0


def test_stats_are_sorted_by_name(conn):
    for name in ("sam", "Alex", "Mia"):
        create_player(conn, name)

    assert [row.name for row in all_player_stats(conn)] == ["Alex", "Mia", "sam"]


def test_player_stats_for_one_player(conn):
    closed_balanced_game(conn, 5000, -5000)
    mia = next(row.player_id for row in all_player_stats(conn) if row.name == "Mia")

    stat = player_stats(conn, mia)

    assert stat.name == "Mia"
    assert stat.net_cents == -5000


def test_player_stats_unknown_player_raises(conn):
    with pytest.raises(PlayerError, match="no player with id 99"):
        player_stats(conn, 99)
