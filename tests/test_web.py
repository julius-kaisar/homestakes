def create_player(client, name, notes=""):
    response = client.post(
        "/players", data={"name": name, "notes": notes}, follow_redirects=False
    )
    assert response.status_code == 303, response.text
    return int(response.headers["location"].rsplit("/", 1)[1])


def create_game(client, label="Friday night", **fields):
    data = {
        "label": label,
        "location": "",
        "small_blind": "",
        "big_blind": "",
        "default_buy_in": "",
    }
    data.update(fields)
    response = client.post("/games", data=data, follow_redirects=False)
    assert response.status_code == 303, response.text
    return int(response.headers["location"].rsplit("/", 1)[1])


def post_ok(client, url, data=None):
    response = client.post(url, data=data or {}, follow_redirects=False)
    assert response.status_code == 303, response.text
    return response


def record(client, game_id, player_id, kind, amount, note=""):
    post_ok(
        client,
        f"/games/{game_id}/transactions",
        {
            "player_id": str(player_id),
            "kind": kind,
            "amount": amount,
            "note": note,
        },
    )


def balanced_game(client):
    alex = create_player(client, "Alex")
    mia = create_player(client, "Mia")
    game_id = create_game(client, "Friday")
    post_ok(client, f"/games/{game_id}/seat", {"player_id": str(alex), "seat": "1"})
    post_ok(client, f"/games/{game_id}/seat", {"player_id": str(mia), "seat": "2"})
    record(client, game_id, alex, "buy_in", "50")
    record(client, game_id, mia, "buy_in", "50")
    record(client, game_id, alex, "cash_out", "80")
    record(client, game_id, mia, "cash_out", "20")
    return game_id, alex, mia


def test_dashboard_empty_has_sections_and_nav(client):
    response = client.get("/")

    assert response.status_code == 200
    for text in (
        "Live games",
        "Recent closed games",
        "/games/new",
        "/players",
        "/stats",
        "/odds",
        "/guide",
    ):
        assert text in response.text


def test_guide_page_explains_odds_and_hand_rankings(client):
    response = client.get("/guide")

    assert response.status_code == 200
    assert "Pot including their bet" in response.text
    assert "Amount to call" in response.text
    for hand in (
        "Royal flush",
        "Straight flush",
        "Four of a kind",
        "Full house",
        "Flush",
        "Straight",
        "Three of a kind",
        "Two pair",
        "One pair",
        "High card",
    ):
        assert hand in response.text


def test_players_page_and_creation(client):
    response = client.get("/players")
    assert response.status_code == 200
    assert "No players yet" in response.text

    player_id = create_player(client, "Alex", "Friday regular")

    detail = client.get(f"/players/{player_id}")
    assert detail.status_code == 200
    assert "Alex" in detail.text
    assert "Friday regular" in detail.text
    assert "$0.00" in detail.text

    listing = client.get("/players")
    assert "Alex" in listing.text


def test_duplicate_player_shows_400_with_message(client):
    create_player(client, "Alex")

    response = client.post("/players", data={"name": "  alex  ", "notes": ""})

    assert response.status_code == 400
    assert "already a player" in response.text


def test_blank_player_name_shows_400(client):
    response = client.post("/players", data={"name": "   ", "notes": ""})

    assert response.status_code == 400
    assert "needs a name" in response.text


def test_unknown_player_and_game_pages_return_404(client):
    assert client.get("/players/999").status_code == 404
    assert client.get("/games/999").status_code == 404


def test_new_game_form_loads(client):
    response = client.get("/games/new")

    assert response.status_code == 200
    assert "Start a game" in response.text
    assert 'action="/games"' in response.text


def test_create_game_with_dollar_amounts(client):
    game_id = create_game(
        client,
        "Friday night",
        location="Kitchen",
        small_blind="0.25",
        big_blind="0.50",
        default_buy_in="$1,000",
    )

    response = client.get(f"/games/{game_id}")

    assert response.status_code == 200
    assert "Friday night" in response.text
    assert "Kitchen" in response.text
    assert "0.25" in response.text
    assert "0.50" in response.text
    assert "$1,000.00" in response.text
    assert "The table balances." in response.text


def test_invalid_game_input_rerenders_with_400(client):
    response = client.post(
        "/games",
        data={"label": "Friday", "big_blind": "-1"},
    )
    assert response.status_code == 400
    assert "big blind cannot be negative" in response.text

    response = client.post(
        "/games",
        data={"label": "Friday", "buy_in": "abc", "default_buy_in": "abc"},
    )
    assert response.status_code == 400
    assert "default buy-in" in response.text


def test_seating_and_unseating_through_the_ui(client):
    player_id = create_player(client, "Alex")
    game_id = create_game(client, "Friday")

    post_ok(client, f"/games/{game_id}/seat", {"player_id": str(player_id), "seat": "3"})
    page = client.get(f"/games/{game_id}")
    assert "Alex" in page.text
    assert "awaiting cash-out" in page.text

    post_ok(client, f"/games/{game_id}/unseat", {"player_id": str(player_id)})
    page = client.get(f"/games/{game_id}")
    assert "No players seated yet." in page.text


def test_seat_requires_a_player(client):
    game_id = create_game(client, "Friday")

    response = client.post(f"/games/{game_id}/seat", data={"player_id": "", "seat": ""})

    assert response.status_code == 400
    assert "choose a player to seat" in response.text


def test_unseat_blocked_when_player_has_transactions(client):
    player_id = create_player(client, "Alex")
    game_id = create_game(client, "Friday")
    post_ok(client, f"/games/{game_id}/seat", {"player_id": str(player_id)})
    record(client, game_id, player_id, "buy_in", "50")

    response = client.post(f"/games/{game_id}/unseat", data={"player_id": str(player_id)})

    assert response.status_code == 400
    assert "already has transactions" in response.text


def test_full_ledger_flow_shows_balance_and_settlement(client):
    game_id, _alex, _mia = balanced_game(client)

    page = client.get(f"/games/{game_id}")

    assert page.status_code == 200
    assert "The table balances." in page.text
    assert "$100.00" in page.text
    assert "Mia" in page.text
    assert "Alex" in page.text
    assert "Mia" in page.text and "Alex" in page.text
    assert "$30.00" in page.text
    assert "Settlement" in page.text


def test_transaction_delete_updates_the_books(client):
    game_id, _alex, _mia = balanced_game(client)
    page = client.get(f"/games/{game_id}")

    # Find one of the transaction delete forms and delete that entry.
    marker = f"/games/{game_id}/transactions/"
    assert marker in page.text
    first_txn_id = page.text.split(marker, 1)[1].split("/delete", 1)[0]
    post_ok(client, f"/games/{game_id}/transactions/{first_txn_id}/delete")

    page = client.get(f"/games/{game_id}")
    assert "The table balances." not in page.text
    assert "short" in page.text or "over" in page.text


def test_invalid_transaction_amount_rerenders_with_400(client):
    player_id = create_player(client, "Alex")
    game_id = create_game(client, "Friday")
    post_ok(client, f"/games/{game_id}/seat", {"player_id": str(player_id)})

    response = client.post(
        f"/games/{game_id}/transactions",
        data={"player_id": str(player_id), "kind": "buy_in", "amount": "0"},
    )
    assert response.status_code == 400
    assert "more than zero" in response.text

    response = client.post(
        f"/games/{game_id}/transactions",
        data={"player_id": str(player_id), "kind": "buy_in", "amount": "abc"},
    )
    assert response.status_code == 400
    assert "not a valid amount" in response.text


def test_close_unbalanced_game_needs_force_then_reopen(client):
    player_id = create_player(client, "Alex")
    game_id = create_game(client, "Friday")
    post_ok(client, f"/games/{game_id}/seat", {"player_id": str(player_id)})
    record(client, game_id, player_id, "buy_in", "50")
    record(client, game_id, player_id, "cash_out", "40")

    refused = client.post(f"/games/{game_id}/close", data={})
    assert refused.status_code == 400
    assert "short by $10.00" in refused.text

    post_ok(client, f"/games/{game_id}/close", {"force": "yes"})
    closed = client.get(f"/games/{game_id}")
    assert "This game is closed and read-only." in closed.text
    assert "Reopen game" in closed.text

    blocked = client.post(
        f"/games/{game_id}/transactions",
        data={"player_id": str(player_id), "kind": "buy_in", "amount": "5"},
    )
    assert blocked.status_code == 400
    assert "closed" in blocked.text

    post_ok(client, f"/games/{game_id}/reopen")
    reopened = client.get(f"/games/{game_id}")
    assert "This game is closed and read-only." not in reopened.text
    assert "Record" in reopened.text


def test_void_restore_and_delete_lifecycle(client):
    game_id = create_game(client, "Mistake night")

    post_ok(client, f"/games/{game_id}/void", {"reason": "Entered twice"})
    page = client.get(f"/games/{game_id}")
    assert "This game is voided" in page.text
    assert "Entered twice" in page.text
    assert "Restore game" in page.text

    post_ok(client, f"/games/{game_id}/restore")
    page = client.get(f"/games/{game_id}")
    assert "This game is voided" not in page.text

    post_ok(client, f"/games/{game_id}/delete")
    assert client.get(f"/games/{game_id}").status_code == 404


def test_stats_and_player_history_after_closed_game(client):
    game_id, alex, _mia = balanced_game(client)
    post_ok(client, f"/games/{game_id}/close")

    stats_page = client.get("/stats")
    assert stats_page.status_code == 200
    assert "Alex" in stats_page.text
    assert "Mia" in stats_page.text
    assert "$30.00" in stats_page.text
    assert "-$30.00" in stats_page.text
    assert "100.0%" in stats_page.text

    detail = client.get(f"/players/{alex}")
    assert "Closed games" in detail.text
    assert "Friday" in detail.text
    assert "$30.00" in detail.text


def test_dashboard_shows_live_then_closed(client):
    closed_id = create_game(client, "Old closed")
    post_ok(client, f"/games/{closed_id}/close")
    live_id = create_game(client, "Tonight")

    page = client.get("/")

    assert page.text.index("Tonight") < page.text.index("Old closed")
    assert f"/games/{live_id}" in page.text


def test_static_stylesheet_is_served(client):
    response = client.get("/static/style.css")

    assert response.status_code == 200
    assert "Home Stakes" in response.text
