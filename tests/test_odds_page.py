def post_odds_page(client, **overrides):
    data = {
        "hole": "",
        "board": "",
        "opponents": "1",
        "trials": "1000",
        "seed": "",
        "pot": "",
        "call": "",
    }
    data.update(overrides)
    return client.post("/odds", data=data)


def test_odds_page_loads_with_form_and_script(client):
    response = client.get("/odds")

    assert response.status_code == 200
    assert "Odds calculator" in response.text
    assert 'id="odds-form"' in response.text
    assert "/static/odds.js" in response.text
    assert 'name="hole"' in response.text
    assert 'value="20000"' in response.text


def test_odds_page_renders_result_server_side(client):
    response = post_odds_page(
        client,
        hole="2c 3d",
        board="As Ks Qs Js Ts",
        opponents="1",
        trials="1000",
        seed="3",
        pot="150",
        call="50",
    )

    assert response.status_code == 200
    assert "50.0%" in response.text
    assert "25.0%" in response.text
    assert "Call is priced in." in response.text
    assert "$150.00" in response.text
    assert "$50.00" in response.text
    assert "1,000" in response.text or "1000 trials" in response.text


def test_odds_page_works_without_pot_odds(client):
    response = post_odds_page(
        client,
        hole="As Ks",
        board="Qs Js Ts 2d 3c",
        trials="1000",
        seed="7",
    )

    assert response.status_code == 200
    assert "100.0%" in response.text
    assert "River" in response.text
    assert "Call is priced in." not in response.text
    assert "Too expensive to call." not in response.text


def test_odds_page_renders_fold_verdict(client):
    response = post_odds_page(
        client,
        hole="2c 3d",
        opponents="1",
        trials="1000",
        seed="5",
        pot="0.01",
        call="100000",
    )

    assert response.status_code == 200
    assert "Too expensive to call." in response.text


def test_odds_page_bad_card_rerenders_with_400_and_keeps_input(client):
    response = post_odds_page(client, hole="As Zz")

    assert response.status_code == 400
    assert "is not a card" in response.text
    assert 'value="As Zz"' in response.text


def test_odds_page_requires_both_pot_and_call(client):
    response = post_odds_page(client, hole="As Kd", pot="100")

    assert response.status_code == 400
    assert "both the pot and the amount to call" in response.text


def test_odds_page_rejects_non_positive_pot_before_simulating(client):
    response = post_odds_page(client, hole="As Kd", trials="1000", pot="-5", call="1")

    assert response.status_code == 400
    assert "pot must be more than zero" in response.text


def test_odds_page_rejects_impossible_board(client):
    response = post_odds_page(client, hole="As Kd", board="2c 3d")

    assert response.status_code == 400
    assert "0, 3, 4 or 5" in response.text


def test_odds_page_rejects_non_numeric_trials(client):
    response = post_odds_page(client, hole="As Kd", trials="lots")

    assert response.status_code == 400
    assert "trials must be a whole number" in response.text


def test_odds_script_is_served(client):
    response = client.get("/static/odds.js")

    assert response.status_code == 200
    assert "/api/odds" in response.text


def test_odds_page_has_hidden_visual_picker_and_card_slots(client):
    response = client.get("/odds")
    html = response.text

    assert response.status_code == 200
    assert 'id="odds-picker" hidden' in html
    assert 'class="manual-entry"' in html
    for heading in ("Your hand", "Flop", "Turn", "River"):
        assert heading in html
    for index in range(7):
        assert f'data-slot="{index}"' in html


def test_odds_page_renders_compact_rank_and_suit_picker(client):
    html = client.get("/odds").text

    assert html.count("pick-btn pick-rank") == 13
    assert html.count("pick-btn pick-suit") == 4
    assert "deck-card" not in html
    for rank in ("A", "K", "Q", "J", "T", "9", "8", "7", "6", "5", "4", "3", "2"):
        assert f'data-rank="{rank}"' in html
    for suit in ("s", "h", "d", "c"):
        assert f'data-suit="{suit}"' in html
    assert 'aria-label="Ace"' in html
    assert 'aria-label="Ten"' in html
    assert ">10</button>" in html
    assert 'aria-label="Hearts"' in html
    for glyph in ("♠", "♥", "♦", "♣"):
        assert glyph in html


def test_odds_picker_is_still_rendered_after_a_validation_error(client):
    response = post_odds_page(client, hole="As Kd", board="Qs Jh 2c", trials="oops")

    assert response.status_code == 400
    assert response.text.count("pick-btn pick-rank") == 13
    assert response.text.count("pick-btn pick-suit") == 4
    assert 'value="As Kd"' in response.text
    assert 'value="Qs Jh 2c"' in response.text


def test_odds_script_wires_the_visual_picker(client):
    script = client.get("/static/odds.js").text

    for fragment in (
        "pick-rank",
        "pick-suit",
        "dataset.rank",
        "dataset.suit",
        "data-slot",
        "js-picker",
        "odds-read",
        "hand.made",
        "draw.needs",
        "/api/odds",
    ):
        assert fragment in script


def test_odds_page_has_hand_readout_markup(client):
    html = client.get("/odds").text

    assert 'id="odds-read"' in html
    assert 'id="odds-read-made"' in html
    assert 'id="odds-read-draws"' in html
    assert 'id="odds-read-list"' in html
    assert "You have" in html
    assert "Waiting on" in html


def test_odds_page_renders_made_hand_and_draws_server_side(client):
    response = post_odds_page(
        client,
        hole="6h 7h",
        board="8h 9h 2c",
        trials="1000",
        seed="1",
    )

    assert response.status_code == 200
    assert "Nine high" in response.text
    assert "Flush draw \u2014 needs another heart (9 outs)" in response.text
    assert "Open-ended straight draw \u2014 needs a 5 or a 10 (8 outs)" in response.text
    assert 'class="hand-read result-hand"' in response.text
    assert "Gutshot" not in response.text


def test_odds_page_renders_gutshot_straight_draw_in_plain_language(client):
    response = post_odds_page(
        client,
        hole="Ac Kd",
        board="Qs Jh 2c",
        trials="1000",
        seed="1",
    )

    assert response.status_code == 200
    assert "Ace high" in response.text
    assert "Gutshot straight draw \u2014 needs a 10 (4 outs)" in response.text


def test_odds_page_hand_readout_for_preflop_and_no_draws(client):
    preflop = post_odds_page(client, hole="As Ks", trials="1000", seed="1")
    assert preflop.status_code == 200
    assert "Ace-King suited" in preflop.text
    assert "No draws yet." not in preflop.text

    flop = post_odds_page(
        client,
        hole="As Kd",
        board="2c 7h 9s",
        trials="1000",
        seed="1",
    )
    assert flop.status_code == 200
    assert "Ace high" in flop.text
    assert "No draws yet." in flop.text
