"""JSON API for the odds calculator."""

from __future__ import annotations

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from homestakes.hand_read import read_hand
from homestakes.odds import pot_odds, required_equity, simulate_equity

router = APIRouter(prefix="/api", tags=["odds"])


class OddsRequest(BaseModel):
    hole: list[str]
    board: list[str] = Field(default_factory=list)
    opponents: int = 1
    trials: int = 20_000
    seed: int | None = None
    pot_before_bet_cents: int | None = None
    bet_to_call_cents: int | None = None


@router.post("/odds")
def calculate_odds(payload: OddsRequest) -> dict[str, object]:
    pot_cents = payload.pot_before_bet_cents
    bet_cents = payload.bet_to_call_cents
    if (pot_cents is None) != (bet_cents is None):
        raise HTTPException(
            status_code=400,
            detail=(
                "pot_before_bet_cents and bet_to_call_cents must be supplied together"
            ),
        )

    try:
        if pot_cents is not None and bet_cents is not None:
            required_equity(pot_cents, bet_cents)
        equity = simulate_equity(
            payload.hole,
            payload.board,
            opponents=payload.opponents,
            trials=payload.trials,
            seed=payload.seed,
        )
        hand = read_hand(payload.hole, payload.board)
        body: dict[str, object] = {
            "win": equity.win,
            "tie": equity.tie,
            "lose": equity.lose,
            "equity": equity.equity,
            "margin_of_error": equity.margin_of_error,
            "trials": equity.trials,
            "street": equity.street,
            "hand": hand.as_dict(),
        }
        if pot_cents is not None and bet_cents is not None:
            verdict = pot_odds(pot_cents, bet_cents, equity.equity)
            body["pot_odds"] = {
                "required_equity": verdict.required_equity,
                "worth_calling": verdict.worth_calling,
                "pot_before_bet_cents": verdict.pot_before_bet_cents,
                "bet_to_call_cents": verdict.bet_to_call_cents,
            }
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return body
