import math

import pytest


def post_odds(client, payload):
    return client.post("/api/odds", json=payload)


def test_api_returns_equity_fields_and_street(client):
    response = post_odds(
        client,
        {
            "hole": ["2c", "3d"],
            "board": ["As", "Ks", "Qs", "Js", "Ts"],
            "opponents": 1,
            "trials": 1000,
            "seed": 3,
        },
    )

    assert response.status_code == 200
    body = response.json()
    assert body == {
        "win": 0,
        "tie": 1000,
        "lose": 0,
        "equity": pytest.approx(0.5),
        "margin_of_error": pytest.approx(math.sqrt(0.25 / 1000)),
        "trials": 1000,
        "street": "river",
        "hand": {"made": "Royal flush", "draws": []},
    }
    assert "pot_odds" not in body


def test_api_returns_preflop_starting_hand(client):
    response = post_odds(
        client,
        {"hole": ["As", "Ks"], "opponents": 1, "trials": 1000, "seed": 1},
    )

    assert response.status_code == 200
    assert response.json()["hand"] == {"made": "Ace-King suited", "draws": []}


def test_api_returns_made_hand_and_draws(client):
    response = post_odds(
        client,
        {
            "hole": ["6h", "7h"],
            "board": ["8h", "9h", "2c"],
            "opponents": 1,
            "trials": 1000,
            "seed": 1,
        },
    )

    assert response.status_code == 200
    body = response.json()
    assert body["street"] == "flop"
    assert body["hand"] == {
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


def test_api_returns_no_draws_on_the_river(client):
    response = post_odds(
        client,
        {
            "hole": ["6h", "7h"],
            "board": ["8h", "9h", "2c", "Ks", "Qc"],
            "opponents": 1,
            "trials": 1000,
            "seed": 1,
        },
    )

    assert response.status_code == 200
    body = response.json()
    assert body["street"] == "river"
    assert body["hand"] == {"made": "King high", "draws": []}


def test_api_defaults_trials_to_twenty_thousand(client):
    response = post_odds(
        client,
        {
            "hole": ["2c", "3d"],
            "board": ["As", "Ks", "Qs", "Js", "Ts"],
            "seed": 1,
        },
    )

    assert response.status_code == 200
    body = response.json()
    assert body["trials"] == 20_000
    assert body["tie"] == 20_000
    assert body["equity"] == pytest.approx(0.5)


def test_api_splits_ties_between_multiple_opponents(client):
    response = post_odds(
        client,
        {
            "hole": ["2c", "3d"],
            "board": ["As", "Ks", "Qs", "Js", "Ts"],
            "opponents": 3,
            "trials": 1000,
            "seed": 2,
        },
    )

    assert response.status_code == 200
    assert response.json()["equity"] == pytest.approx(0.25)


def test_api_includes_pot_odds_when_requested(client):
    response = post_odds(
        client,
        {
            "hole": ["As", "Ks"],
            "board": ["Qs", "Js", "Ts", "2d", "3c"],
            "trials": 1000,
            "seed": 7,
            "pot_cents": 150,
            "call_cents": 50,
        },
    )

    assert response.status_code == 200
    body = response.json()
    assert body["equity"] == 1.0
    assert body["pot_odds"] == {
        "required_equity": pytest.approx(0.25),
        "worth_calling": True,
        "pot_cents": 150,
        "call_cents": 50,
    }


def test_api_can_recommend_a_fold(client):
    response = post_odds(
        client,
        {
            "hole": ["2c", "3d"],
            "opponents": 1,
            "trials": 1000,
            "seed": 5,
            "pot_cents": 1,
            "call_cents": 10_000_000,
        },
    )

    assert response.status_code == 200
    body = response.json()
    assert body["equity"] < 0.45
    assert body["pot_odds"]["required_equity"] == pytest.approx(10_000_000 / 10_000_001)
    assert body["pot_odds"]["worth_calling"] is False


def test_api_accepts_flop_and_turn_boards(client):
    for board, street in (
        (["2c", "7d", "9h"], "flop"),
        (["2c", "7d", "9h", "Js"], "turn"),
    ):
        response = post_odds(
            client,
            {
                "hole": ["As", "Kd"],
                "board": board,
                "trials": 1000,
                "seed": 1,
            },
        )
        assert response.status_code == 200
        assert response.json()["street"] == street


@pytest.mark.parametrize(
    ("payload", "fragment"),
    [
        ({"hole": ["As", "Zz"]}, "is not a card"),
        ({"hole": ["As"]}, "exactly 2"),
        ({"hole": ["As", "Kd"], "board": ["2c"]}, "0, 3, 4 or 5"),
        (
            {"hole": ["As", "Kd"], "board": ["As", "7d", "9h"]},
            "appears more than once",
        ),
        ({"hole": ["As", "Kd"], "opponents": 10}, "between 1 and 9"),
        ({"hole": ["As", "Kd"], "trials": 500}, "between 1,000 and 200,000"),
        ({"hole": ["As", "Kd"], "trials": 200_001}, "between 1,000 and 200,000"),
        (
            {"hole": ["As", "Kd"], "pot_cents": 150},
            "supplied together",
        ),
        (
            {"hole": ["As", "Kd"], "call_cents": 50},
            "supplied together",
        ),
        (
            {
                "hole": ["As", "Kd"],
                "pot_cents": 0,
                "call_cents": 50,
            },
            "pot must be more than zero",
        ),
        (
            {
                "hole": ["As", "Kd"],
                "pot_cents": 150,
                "call_cents": -5,
            },
            "amount to call",
        ),
    ],
)
def test_api_rejects_invalid_input_with_readable_400(client, payload, fragment):
    response = post_odds(client, payload)

    assert response.status_code == 400
    assert fragment in response.json()["detail"]


def test_api_missing_hole_returns_400(client):
    response = post_odds(client, {"board": [], "trials": 1000})

    assert response.status_code == 400
    assert "hole" in response.json()["detail"]


def test_api_rejects_unknown_fields(client):
    response = post_odds(
        client,
        {
            "hole": ["As", "Kd"],
            "pot_before_bet_cents": 100,
            "bet_to_call_cents": 50,
        },
    )

    assert response.status_code == 400
    assert "Extra inputs are not permitted" in response.json()["detail"]


def test_api_malformed_json_returns_400(client):
    response = client.post(
        "/api/odds",
        content="{not json",
        headers={"content-type": "application/json"},
    )

    assert response.status_code == 400
    assert "detail" in response.json()
