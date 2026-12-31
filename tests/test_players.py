import pytest

from homestakes.services.players import (
    PlayerError,
    create_player,
    get_player,
    list_players,
)


def test_create_and_get_player(conn):
    player_id = create_player(conn, "  Alex  ", "  Friday regular  ")

    player = get_player(conn, player_id)
    assert player["name"] == "Alex"
    assert player["notes"] == "Friday regular"
    assert player["created_at"].endswith("Z")


def test_notes_default_to_empty(conn):
    player_id = create_player(conn, "Mia")

    assert get_player(conn, player_id)["notes"] == ""


def test_names_must_be_unique_ignoring_case_and_whitespace(conn):
    create_player(conn, "Alex")

    with pytest.raises(PlayerError, match="already a player"):
        create_player(conn, "  alex  ")


def test_blank_names_are_rejected(conn):
    with pytest.raises(PlayerError, match="needs a name"):
        create_player(conn, "   ")


def test_unknown_player_raises(conn):
    with pytest.raises(PlayerError, match="no player with id 42"):
        get_player(conn, 42)


def test_list_players_is_sorted_case_insensitively(conn):
    for name in ("sam", "Alex", "Mia"):
        create_player(conn, name)

    assert [row["name"] for row in list_players(conn)] == ["Alex", "Mia", "sam"]


def test_list_players_empty(conn):
    assert list_players(conn) == []
