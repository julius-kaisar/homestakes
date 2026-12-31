import csv
import io

from homestakes import __version__


def seed_ledger(client):
    alex = (
        client.post(
            "/players", data={"name": "Alex", "notes": ""}, follow_redirects=False
        )
        .headers["location"]
        .rsplit("/", 1)[1]
    )
    mia = (
        client.post("/players", data={"name": "Mia", "notes": ""}, follow_redirects=False)
        .headers["location"]
        .rsplit("/", 1)[1]
    )
    game_id = (
        client.post(
            "/games",
            data={
                "label": "Friday night",
                "location": "Kitchen",
                "small_blind": "0.25",
                "big_blind": "0.50",
                "default_buy_in": "50",
            },
            follow_redirects=False,
        )
        .headers["location"]
        .rsplit("/", 1)[1]
    )
    for player_id, seat in ((alex, "1"), (mia, "2")):
        client.post(
            f"/games/{game_id}/seat",
            data={"player_id": player_id, "seat": seat},
            follow_redirects=False,
        )
    moves = [
        (alex, "buy_in", "50"),
        (mia, "buy_in", "50"),
        (alex, "cash_out", "80"),
        (mia, "cash_out", "20"),
    ]
    for player_id, kind, amount in moves:
        client.post(
            f"/games/{game_id}/transactions",
            data={"player_id": player_id, "kind": kind, "amount": amount, "note": ""},
            follow_redirects=False,
        )
    client.post(f"/games/{game_id}/close", data={}, follow_redirects=False)
    return int(game_id), int(alex), int(mia)


def test_games_csv_has_header_and_game_row(client):
    game_id, _alex, _mia = seed_ledger(client)

    response = client.get("/export/games.csv")

    assert response.status_code == 200
    assert response.headers["content-type"].startswith("text/csv")
    assert "attachment" in response.headers["content-disposition"]
    assert "games.csv" in response.headers["content-disposition"]

    rows = list(csv.DictReader(io.StringIO(response.text)))
    assert len(rows) == 1
    row = rows[0]
    assert row["id"] == str(game_id)
    assert row["label"] == "Friday night"
    assert row["location"] == "Kitchen"
    assert row["status"] == "closed"
    assert row["voided"] == "no"
    assert row["players"] == "2"
    assert row["small_blind_cents"] == "25"
    assert row["big_blind_cents"] == "50"
    assert row["default_buy_in_cents"] == "5000"
    assert row["total_buy_in_cents"] == "10000"
    assert row["total_cash_out_cents"] == "10000"
    assert row["total_adjustment_cents"] == "0"
    assert row["discrepancy_cents"] == "0"
    assert row["balanced"] == "yes"


def test_games_csv_includes_live_and_voided_games(client):
    seed_ledger(client)
    live_id = (
        client.post(
            "/games",
            data={"label": "Live game"},
            follow_redirects=False,
        )
        .headers["location"]
        .rsplit("/", 1)[1]
    )
    void_id = (
        client.post(
            "/games",
            data={"label": "Void game"},
            follow_redirects=False,
        )
        .headers["location"]
        .rsplit("/", 1)[1]
    )
    client.post(
        f"/games/{void_id}/void",
        data={"reason": "Test void"},
        follow_redirects=False,
    )

    rows = list(csv.DictReader(io.StringIO(client.get("/export/games.csv").text)))

    assert [row["id"] for row in rows] == ["1", str(live_id), str(void_id)]
    assert rows[1]["status"] == "live"
    assert rows[2]["voided"] == "yes"
    assert rows[2]["void_reason"] == "Test void"


def test_games_csv_empty_database_has_header_only(client):
    response = client.get("/export/games.csv")

    rows = list(csv.reader(io.StringIO(response.text)))

    assert len(rows) == 1
    assert rows[0][0] == "id"
    assert "balanced" in rows[0]


def test_backup_json_contains_all_tables(client):
    game_id, alex, _mia = seed_ledger(client)

    response = client.get("/export/backup.json")

    assert response.status_code == 200
    assert response.headers["content-type"].startswith("application/json")
    assert "attachment" in response.headers["content-disposition"]
    assert "homestakes-backup.json" in response.headers["content-disposition"]

    body = response.json()
    assert body["version"] == __version__
    assert body["exported_at"].endswith("Z")
    assert [player["name"] for player in body["players"]] == ["Alex", "Mia"]
    assert len(body["games"]) == 1
    assert body["games"][0]["id"] == game_id
    assert body["games"][0]["status"] == "closed"
    assert len(body["game_players"]) == 2
    assert len(body["transactions"]) == 4
    assert sum(t["amount_cents"] for t in body["transactions"]) == 20000
    assert {gp["player_id"] for gp in body["game_players"]} == {
        alex,
        body["players"][1]["id"],
    }


def test_backup_json_empty_database(client):
    body = client.get("/export/backup.json").json()

    assert body["players"] == []
    assert body["games"] == []
    assert body["game_players"] == []
    assert body["transactions"] == []
