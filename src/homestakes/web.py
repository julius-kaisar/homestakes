"""Server-rendered HTML pages for Home Stakes."""

from __future__ import annotations

import sqlite3

from fastapi import APIRouter, Depends, Form, Request
from fastapi.responses import HTMLResponse, RedirectResponse

from homestakes.cards import parse_card_text
from homestakes.deps import get_conn
from homestakes.hand_read import read_hand
from homestakes.money import parse_money
from homestakes.odds import pot_odds, required_equity, simulate_equity
from homestakes.services.games import (
    GameError,
    create_game,
    get_game,
    list_games,
    list_seats,
    seat_player,
    unseat_player,
)
from homestakes.services.ledger import (
    KINDS,
    delete_txn,
    game_summary,
    game_transactions,
    record,
)
from homestakes.services.lifecycle import (
    close_game,
    delete_game,
    reopen_game,
    restore_game,
    void_game,
)
from homestakes.services.players import (
    PlayerError,
    create_player,
    get_player,
    list_players,
)
from homestakes.services.settlement import settle
from homestakes.services.stats import (
    all_player_stats,
    player_game_history,
    player_stats,
)
from homestakes.templating import templates

router = APIRouter()


def _render(
    request: Request,
    name: str,
    context: dict[str, object] | None = None,
    status_code: int = 200,
) -> HTMLResponse:
    return templates.TemplateResponse(
        request, name, context or {}, status_code=status_code
    )


def _not_found(request: Request, message: str) -> HTMLResponse:
    return _render(request, "error.html", {"message": message}, status_code=404)


def _parse_int(text: str, message: str) -> int:
    clean = text.strip()
    if not clean:
        raise ValueError(message)
    try:
        return int(clean)
    except ValueError as exc:
        raise ValueError(message) from exc


def _parse_optional_seat(text: str) -> int | None:
    clean = text.strip()
    if not clean:
        return None
    seat = _parse_int(clean, "seat must be a whole number")
    if seat < 1:
        raise ValueError("seat must be a whole number of 1 or more")
    return seat


def _money_or_zero(text: str, label: str) -> int:
    clean = text.strip()
    if not clean:
        return 0
    try:
        return parse_money(clean)
    except ValueError as exc:
        raise ValueError(f"{label}: {exc}") from exc


def _parse_pot_inputs(pot: str, call: str) -> tuple[int | None, int | None]:
    pot_text, call_text = pot.strip(), call.strip()
    if not pot_text and not call_text:
        return None, None
    if not pot_text or not call_text:
        raise ValueError("enter both the pot and the amount to call to check pot odds")
    return parse_money(pot_text), parse_money(call_text)


# --- Dashboard -------------------------------------------------------------


@router.get("/", response_class=HTMLResponse)
def dashboard(request: Request, conn: sqlite3.Connection = Depends(get_conn)):
    games = list_games(conn)
    live = [g for g in games if g["status"] == "live" and not g["voided"]]
    closed = [g for g in games if g["status"] == "closed" and not g["voided"]]
    voided = [g for g in games if g["voided"]]
    return _render(
        request, "index.html", {"live": live, "closed": closed, "voided": voided}
    )


# --- Players ---------------------------------------------------------------


@router.get("/players", response_class=HTMLResponse)
def players_page(request: Request, conn: sqlite3.Connection = Depends(get_conn)):
    return _render(
        request,
        "players.html",
        {"players": list_players(conn), "name": "", "notes": ""},
    )


@router.post("/players", response_class=HTMLResponse)
def create_player_form(
    request: Request,
    name: str = Form(""),
    notes: str = Form(""),
    conn: sqlite3.Connection = Depends(get_conn),
):
    try:
        player_id = create_player(conn, name, notes)
    except PlayerError as exc:
        return _render(
            request,
            "players.html",
            {
                "players": list_players(conn),
                "name": name,
                "notes": notes,
                "error": str(exc),
            },
            status_code=400,
        )
    return RedirectResponse(f"/players/{player_id}", status_code=303)


@router.get("/players/{player_id}", response_class=HTMLResponse)
def player_detail_page(
    request: Request,
    player_id: int,
    conn: sqlite3.Connection = Depends(get_conn),
):
    try:
        player = get_player(conn, player_id)
        stats = player_stats(conn, player_id)
        history = player_game_history(conn, player_id)
    except PlayerError as exc:
        return _not_found(request, str(exc))
    return _render(
        request,
        "player_detail.html",
        {"player": player, "stats": stats, "history": history},
    )


# --- Games -----------------------------------------------------------------


@router.get("/games/new", response_class=HTMLResponse)
def new_game_page(request: Request):
    return _render(
        request,
        "game_new.html",
        {
            "form": {
                "label": "",
                "location": "",
                "small_blind": "",
                "big_blind": "",
                "default_buy_in": "",
            }
        },
    )


@router.post("/games", response_class=HTMLResponse)
def create_game_form(
    request: Request,
    label: str = Form(""),
    location: str = Form(""),
    small_blind: str = Form(""),
    big_blind: str = Form(""),
    default_buy_in: str = Form(""),
    conn: sqlite3.Connection = Depends(get_conn),
):
    form = {
        "label": label,
        "location": location,
        "small_blind": small_blind,
        "big_blind": big_blind,
        "default_buy_in": default_buy_in,
    }
    try:
        game_id = create_game(
            conn,
            label,
            location=location,
            small_blind_cents=_money_or_zero(small_blind, "small blind"),
            big_blind_cents=_money_or_zero(big_blind, "big blind"),
            default_buy_in_cents=_money_or_zero(default_buy_in, "default buy-in"),
        )
    except ValueError as exc:
        return _render(
            request, "game_new.html", {"form": form, "error": str(exc)}, status_code=400
        )
    return RedirectResponse(f"/games/{game_id}", status_code=303)


def _game_page(
    request: Request,
    conn: sqlite3.Connection,
    game_id: int,
    *,
    error: str | None = None,
    status_code: int = 200,
) -> HTMLResponse:
    try:
        game = get_game(conn, game_id)
    except GameError as exc:
        return _not_found(request, str(exc))

    seats = list_seats(conn, game_id)
    summary = game_summary(conn, game_id)
    transactions = game_transactions(conn, game_id)
    settlement = settle(conn, game_id)
    seat_numbers = {row["id"]: row["seat"] for row in seats}
    editable = not game["voided"] and game["status"] == "live"
    return _render(
        request,
        "game_detail.html",
        {
            "game": game,
            "seats": seats,
            "summary": summary,
            "transactions": transactions,
            "settlement": settlement,
            "players": list_players(conn),
            "seated_ids": {row["id"] for row in seats},
            "players_with_txns": {row["player_id"] for row in transactions},
            "seat_numbers": seat_numbers,
            "kind_labels": {
                "buy_in": "Buy-in",
                "cash_out": "Cash-out",
                "adjustment": "Adjustment",
            },
            "editable": editable,
            "error": error,
        },
        status_code=status_code,
    )


@router.get("/games/{game_id}", response_class=HTMLResponse)
def game_detail_page(
    request: Request, game_id: int, conn: sqlite3.Connection = Depends(get_conn)
):
    return _game_page(request, conn, game_id)


@router.post("/games/{game_id}/seat", response_class=HTMLResponse)
def seat_form(
    request: Request,
    game_id: int,
    player_id: str = Form(""),
    seat: str = Form(""),
    conn: sqlite3.Connection = Depends(get_conn),
):
    try:
        seat_player(
            conn,
            game_id,
            _parse_int(player_id, "choose a player to seat"),
            seat=_parse_optional_seat(seat),
        )
    except ValueError as exc:
        return _game_page(request, conn, game_id, error=str(exc), status_code=400)
    return RedirectResponse(f"/games/{game_id}", status_code=303)


@router.post("/games/{game_id}/unseat", response_class=HTMLResponse)
def unseat_form(
    request: Request,
    game_id: int,
    player_id: str = Form(""),
    conn: sqlite3.Connection = Depends(get_conn),
):
    try:
        unseat_player(conn, game_id, _parse_int(player_id, "choose a player to unseat"))
    except ValueError as exc:
        return _game_page(request, conn, game_id, error=str(exc), status_code=400)
    return RedirectResponse(f"/games/{game_id}", status_code=303)


@router.post("/games/{game_id}/transactions", response_class=HTMLResponse)
def add_transaction_form(
    request: Request,
    game_id: int,
    player_id: str = Form(""),
    kind: str = Form(""),
    amount: str = Form(""),
    note: str = Form(""),
    conn: sqlite3.Connection = Depends(get_conn),
):
    try:
        if kind not in KINDS:
            raise ValueError("choose a transaction type")
        record(
            conn,
            game_id,
            _parse_int(player_id, "choose a player"),
            kind,
            parse_money(amount),
            note,
        )
    except ValueError as exc:
        return _game_page(request, conn, game_id, error=str(exc), status_code=400)
    return RedirectResponse(f"/games/{game_id}", status_code=303)


@router.post("/games/{game_id}/transactions/{txn_id}/delete", response_class=HTMLResponse)
def delete_transaction_form(
    request: Request,
    game_id: int,
    txn_id: int,
    conn: sqlite3.Connection = Depends(get_conn),
):
    try:
        delete_txn(conn, txn_id, game_id=game_id)
    except ValueError as exc:
        return _game_page(request, conn, game_id, error=str(exc), status_code=400)
    return RedirectResponse(f"/games/{game_id}", status_code=303)


@router.post("/games/{game_id}/close", response_class=HTMLResponse)
def close_form(
    request: Request,
    game_id: int,
    force: str = Form(""),
    conn: sqlite3.Connection = Depends(get_conn),
):
    try:
        close_game(conn, game_id, force=bool(force))
    except ValueError as exc:
        return _game_page(request, conn, game_id, error=str(exc), status_code=400)
    return RedirectResponse(f"/games/{game_id}", status_code=303)


@router.post("/games/{game_id}/reopen", response_class=HTMLResponse)
def reopen_form(
    request: Request, game_id: int, conn: sqlite3.Connection = Depends(get_conn)
):
    try:
        reopen_game(conn, game_id)
    except ValueError as exc:
        return _game_page(request, conn, game_id, error=str(exc), status_code=400)
    return RedirectResponse(f"/games/{game_id}", status_code=303)


@router.post("/games/{game_id}/void", response_class=HTMLResponse)
def void_form(
    request: Request,
    game_id: int,
    reason: str = Form(""),
    conn: sqlite3.Connection = Depends(get_conn),
):
    try:
        void_game(conn, game_id, reason)
    except ValueError as exc:
        return _game_page(request, conn, game_id, error=str(exc), status_code=400)
    return RedirectResponse(f"/games/{game_id}", status_code=303)


@router.post("/games/{game_id}/restore", response_class=HTMLResponse)
def restore_form(
    request: Request, game_id: int, conn: sqlite3.Connection = Depends(get_conn)
):
    try:
        restore_game(conn, game_id)
    except ValueError as exc:
        return _game_page(request, conn, game_id, error=str(exc), status_code=400)
    return RedirectResponse(f"/games/{game_id}", status_code=303)


@router.post("/games/{game_id}/delete", response_class=HTMLResponse)
def delete_form(
    request: Request, game_id: int, conn: sqlite3.Connection = Depends(get_conn)
):
    try:
        delete_game(conn, game_id)
    except ValueError as exc:
        return _game_page(request, conn, game_id, error=str(exc), status_code=400)
    return RedirectResponse("/", status_code=303)


# --- Stats -----------------------------------------------------------------


@router.get("/stats", response_class=HTMLResponse)
def stats_page(request: Request, conn: sqlite3.Connection = Depends(get_conn)):
    return _render(request, "stats.html", {"stats": all_player_stats(conn)})


# --- Guide -----------------------------------------------------------------


@router.get("/guide", response_class=HTMLResponse)
def guide_page(request: Request):
    return _render(request, "guide.html")


# --- Odds calculator -------------------------------------------------------

ODDS_DEFAULTS = {
    "hole": "",
    "board": "",
    "opponents": "1",
    "trials": "20000",
    "seed": "",
    "pot": "",
    "call": "",
}

_PICKER_RANKS = [
    {"code": "A", "text": "A", "label": "Ace"},
    {"code": "K", "text": "K", "label": "King"},
    {"code": "Q", "text": "Q", "label": "Queen"},
    {"code": "J", "text": "J", "label": "Jack"},
    {"code": "T", "text": "10", "label": "Ten"},
    {"code": "9", "text": "9", "label": "Nine"},
    {"code": "8", "text": "8", "label": "Eight"},
    {"code": "7", "text": "7", "label": "Seven"},
    {"code": "6", "text": "6", "label": "Six"},
    {"code": "5", "text": "5", "label": "Five"},
    {"code": "4", "text": "4", "label": "Four"},
    {"code": "3", "text": "3", "label": "Three"},
    {"code": "2", "text": "2", "label": "Two"},
]
_PICKER_SUITS = [
    {"code": "s", "glyph": "♠", "label": "Spades", "tone": "black"},
    {"code": "h", "glyph": "♥", "label": "Hearts", "tone": "red"},
    {"code": "d", "glyph": "♦", "label": "Diamonds", "tone": "red"},
    {"code": "c", "glyph": "♣", "label": "Clubs", "tone": "black"},
]


def _picker_context() -> dict[str, object]:
    return {"ranks": _PICKER_RANKS, "suits": _PICKER_SUITS}


@router.get("/odds", response_class=HTMLResponse)
def odds_page(request: Request):
    return _render(
        request,
        "odds.html",
        {"form": dict(ODDS_DEFAULTS), "result": None, "hand": None} | _picker_context(),
    )


@router.post("/odds", response_class=HTMLResponse)
def odds_submit(
    request: Request,
    hole: str = Form(""),
    board: str = Form(""),
    opponents: str = Form("1"),
    trials: str = Form("20000"),
    seed: str = Form(""),
    pot: str = Form(""),
    call: str = Form(""),
):
    form = {
        "hole": hole,
        "board": board,
        "opponents": opponents,
        "trials": trials,
        "seed": seed,
        "pot": pot,
        "call": call,
    }
    context: dict[str, object] = {
        "form": form,
        "result": None,
        "pot_result": None,
        "hand": None,
    } | _picker_context()
    try:
        hole_cards = parse_card_text(hole)
        board_cards = parse_card_text(board)
        opponents_count = _parse_int(opponents, "opponents must be a whole number")
        trials_count = _parse_int(trials, "trials must be a whole number")
        seed_value = (
            None if not seed.strip() else _parse_int(seed, "seed must be a whole number")
        )
        pot_cents, call_cents = _parse_pot_inputs(pot, call)
        if pot_cents is not None and call_cents is not None:
            required_equity(pot_cents, call_cents)
        result = simulate_equity(
            hole_cards,
            board_cards,
            opponents=opponents_count,
            trials=trials_count,
            seed=seed_value,
        )
        hand = read_hand(hole_cards, board_cards)
        pot_result = None
        if pot_cents is not None and call_cents is not None:
            pot_result = pot_odds(pot_cents, call_cents, result.equity)
    except ValueError as exc:
        return _render(
            request,
            "odds.html",
            context | {"error": str(exc)},
            status_code=400,
        )
    return _render(
        request,
        "odds.html",
        context | {"result": result, "pot_result": pot_result, "hand": hand},
    )
