import pytest

from homestakes.services.games import (
    GameError,
    create_game,
    get_game,
    list_games,
    list_seats,
    seat_player,
    unseat_player,
)
from homestakes.services.players import create_player


def test_create_game_with_defaults(conn):
    game_id = create_game(conn, "  Friday night  ")

    game = get_game(conn, game_id)
    assert game["label"] == "Friday night"
    assert game["location"] == ""
    assert game["small_blind_cents"] == 0
    assert game["big_blind_cents"] == 0
    assert game["default_buy_in_cents"] == 0
    assert game["status"] == "live"
    assert game["voided"] == 0
    assert game["started_at"].endswith("Z")
    assert game["ended_at"] is None


def test_create_game_with_details(conn):
    game_id = create_game(
        conn,
        "Thursday",
        location="  Kitchen  ",
        small_blind_cents=25,
        big_blind_cents=50,
        default_buy_in_cents=5000,
    )

    game = get_game(conn, game_id)
    assert game["location"] == "Kitchen"
    assert game["small_blind_cents"] == 25
    assert game["big_blind_cents"] == 50
    assert game["default_buy_in_cents"] == 5000


def test_game_needs_a_label(conn):
    with pytest.raises(GameError, match="needs a label"):
        create_game(conn, "   ")


@pytest.mark.parametrize(
    ("field", "message"),
    [
        ("small_blind_cents", "small blind"),
        ("big_blind_cents", "big blind"),
        ("default_buy_in_cents", "default buy-in"),
    ],
)
def test_money_settings_cannot_be_negative(conn, field, message):
    with pytest.raises(GameError, match=message):
        create_game(conn, "Friday", **{field: -1})


def test_unknown_game_raises(conn):
    with pytest.raises(GameError, match="no game with id 99"):
        get_game(conn, 99)


def test_list_games_puts_live_games_first(conn):
    older = create_game(conn, "Old closed game")
    live = create_game(conn, "Live game")
    with conn:
        conn.execute("UPDATE game SET status = 'closed' WHERE id = ?", (older,))

    games = list_games(conn)

    assert [row["id"] for row in games] == [live, older]
    assert games[0]["player_count"] == 0
    assert games[0]["buy_in_cents"] == 0


def test_seat_player_and_reseat_updates_seat(conn):
    game_id = create_game(conn, "Friday")
    player_id = create_player(conn, "Alex")

    seat_player(conn, game_id, player_id, seat=3)
    seat_player(conn, game_id, player_id, seat=1)

    seats = list_seats(conn, game_id)
    assert len(seats) == 1
    assert seats[0]["id"] == player_id
    assert seats[0]["seat"] == 1


def test_list_seats_orders_by_seat_then_name(conn):
    game_id = create_game(conn, "Friday")
    seated = create_player(conn, "Seated")
    waitlist = create_player(conn, "Waitlist")
    second = create_player(conn, "Second")
    first = create_player(conn, "First")

    seat_player(conn, game_id, waitlist)
    seat_player(conn, game_id, second, seat=2)
    seat_player(conn, game_id, seated, seat=1)
    seat_player(conn, game_id, first, seat=1)

    assert [row["name"] for row in list_seats(conn, game_id)] == [
        "First",
        "Seated",
        "Second",
        "Waitlist",
    ]


def test_seat_unknown_player_or_game_is_rejected(conn):
    game_id = create_game(conn, "Friday")
    player_id = create_player(conn, "Alex")

    with pytest.raises(GameError, match="no player with id 42"):
        seat_player(conn, game_id, 42)
    with pytest.raises(GameError, match="no game with id 42"):
        seat_player(conn, 42, player_id)


def test_cannot_seat_in_closed_or_voided_game(conn):
    game_id = create_game(conn, "Friday")
    player_id = create_player(conn, "Alex")

    with conn:
        conn.execute("UPDATE game SET status = 'closed' WHERE id = ?", (game_id,))
    with pytest.raises(GameError, match="closed"):
        seat_player(conn, game_id, player_id)

    with conn:
        conn.execute(
            "UPDATE game SET status = 'live', voided = 1 WHERE id = ?", (game_id,)
        )
    with pytest.raises(GameError, match="voided"):
        seat_player(conn, game_id, player_id)


def test_unseat_player_without_transactions(conn):
    game_id = create_game(conn, "Friday")
    player_id = create_player(conn, "Alex")
    seat_player(conn, game_id, player_id)

    unseat_player(conn, game_id, player_id)

    assert list_seats(conn, game_id) == []


def test_unseat_requires_player_to_be_seated(conn):
    game_id = create_game(conn, "Friday")
    player_id = create_player(conn, "Alex")

    with pytest.raises(GameError, match="not seated"):
        unseat_player(conn, game_id, player_id)


def test_unseat_blocked_when_player_has_transactions(conn):
    game_id = create_game(conn, "Friday")
    player_id = create_player(conn, "Alex")
    seat_player(conn, game_id, player_id)
    with conn:
        conn.execute(
            """INSERT INTO txn (game_id, player_id, kind, amount_cents, created_at)
               VALUES (?, ?, 'buy_in', 5000, '2026-01-01T00:00:00Z')""",
            (game_id, player_id),
        )

    with pytest.raises(GameError, match="already has transactions"):
        unseat_player(conn, game_id, player_id)


def test_cannot_unseat_from_closed_game(conn):
    game_id = create_game(conn, "Friday")
    player_id = create_player(conn, "Alex")
    seat_player(conn, game_id, player_id)
    with conn:
        conn.execute("UPDATE game SET status = 'closed' WHERE id = ?", (game_id,))

    with pytest.raises(GameError, match="closed"):
        unseat_player(conn, game_id, player_id)
