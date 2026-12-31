# Home Stakes — Product Specification

This document is the source of truth for the product: the domain model, API
and page behaviour the app implements.

## 1. Purpose

Home Stakes is a local web app for running the money side of a home Texas
Hold'em game:

- Track players, buy-ins, rebuys, cash-outs and adjustments.
- Check that the table balances and compute who pays whom.
- Show long-run player results across settled games.
- Estimate hand equity and compare it with the price of a call.

Home Stakes never moves money and never touches payment accounts. The MVP has no
login and is meant for a trusted local network.

## 2. Domain model

All storage is SQLite. Timestamps are UTC ISO-8601 text. Money is integer cents.

### `player`

| Column | Type | Notes |
| --- | --- | --- |
| `id` | INTEGER PK | autoincrement |
| `name` | TEXT | required, trimmed, unique case-insensitively |
| `notes` | TEXT | optional, default empty |
| `created_at` | TEXT | UTC ISO-8601 |

Players cannot be deleted in the MVP.

### `game`

| Column | Type | Notes |
| --- | --- | --- |
| `id` | INTEGER PK | autoincrement |
| `label` | TEXT | required, trimmed |
| `location` | TEXT | optional |
| `small_blind_cents` | INTEGER | `>= 0`, default 0 |
| `big_blind_cents` | INTEGER | `>= 0`, default 0 |
| `default_buy_in_cents` | INTEGER | `>= 0`, default 0 |
| `status` | TEXT | `live` or `closed` |
| `voided` | INTEGER | 0 or 1, default 0 |
| `void_reason` | TEXT | optional |
| `started_at` | TEXT | UTC ISO-8601 |
| `ended_at` | TEXT | UTC ISO-8601 or NULL |

### `game_player`

Seats a player in a game.

| Column | Type | Notes |
| --- | --- | --- |
| `game_id` | INTEGER | FK game, cascade delete |
| `player_id` | INTEGER | FK player |
| `seat` | INTEGER | optional |

Primary key: `(game_id, player_id)`.

### `txn`

A money entry for a seated player in a game.

| Column | Type | Notes |
| --- | --- | --- |
| `id` | INTEGER PK | autoincrement |
| `game_id` | INTEGER | FK game, cascade delete |
| `player_id` | INTEGER | FK player |
| `kind` | TEXT | `buy_in`, `cash_out` or `adjustment` |
| `amount_cents` | INTEGER | see rules below |
| `note` | TEXT | optional |
| `created_at` | TEXT | UTC ISO-8601 |

## 3. Ledger rules

- `buy_in`: `amount_cents > 0`.
- `cash_out`: `amount_cents >= 0` (zero records a busted player).
- `adjustment`: `amount_cents != 0` (positive or negative correction).
- A transaction requires the game to be `live` and not voided.
- A transaction requires the player to be seated in the game.
- A player with any transaction in a game cannot be unseated.
- A transaction can be deleted only while its game is `live` and not voided.
- A player can be seated again in a game; adding an existing seat updates the
  optional seat value.

For each player:

```text
net_cents = sum(cash_out) + sum(adjustment) - sum(buy_in)
```

For the game:

```text
total_buy_in_cents  = sum of buy-ins
total_cash_out_cents = sum of cash-outs
total_adjustment_cents = sum of adjustments
discrepancy_cents = total_cash_out_cents + total_adjustment_cents
                    - total_buy_in_cents
                  = sum(net_cents)
```

- Balanced when `discrepancy_cents == 0`.
- `discrepancy_cents < 0`: table is **short** by that amount.
- `discrepancy_cents > 0`: table is **over** by that amount.
- The summary must also list seated players who have not cashed out yet.

## 4. Game lifecycle

- New games start `live`.
- `close(force=False)` fails with a helpful error when the game is not balanced.
  `force=True` closes anyway.
- A closed game is read-only: seating, unseating, transactions and transaction
  deletes are rejected until the game is reopened.
- `reopen` sets a non-voided game back to `live` and clears `ended_at`.
- A voided game keeps all rows but cannot be edited; stats exclude it. A voided
  game must be restored before it can be reopened or edited.
- `restore` clears the void flag and reason.
- `delete_game` permanently removes the game plus its seats and transactions.
  The UI asks for confirmation.

## 5. Settlement

Settlement is computed on demand for a balanced game.

- Winners have `net_cents > 0`; losers have `net_cents < 0`; zero-net players
  are ignored.
- Sort losers by amount owed descending, then by player id.
- Sort winners by amount due descending, then by player id.
- Repeatedly match the largest remaining loser with the largest remaining
  winner; transfer the smaller of the two remaining amounts.
- Output a deterministic list of payments:
  `from_player_id`, `from_name`, `to_player_id`, `to_name`, `amount_cents`.
- When the game is not balanced, return `balanced = false`, the discrepancy,
  and no payments.
- Guarantees for a balanced game: payments sum to total winnings and the number
  of payments is at most `players_with_nonzero_net - 1`.

## 6. Player stats

For each player, across **closed, non-voided** games in which they have at least
one transaction:

- `games_played`
- `net_cents` (sum of game nets)
- `best_game_cents` (highest single-game net; 0 when no games)
- `worst_game_cents` (lowest single-game net; 0 when no games)
- `wins` (games with net > 0)
- `win_rate` (`wins / games_played`, or 0.0 when no games)

## 7. Odds calculator

### Card input

- Format: rank then suit, e.g. `As`, `Td`, `10c`, `Kh`.
- Ranks: `2`-`9`, `T` or `10`, `J`, `Q`, `K`, `A`.
- Suits: `s`, `h`, `d`, `c`; input is trimmed and case-insensitive.
- Hole cards: exactly 2.
- Board: 0, 3, 4 or 5 cards (preflop, flop, turn, river).
- No card may appear twice across hole and board.

### Hand evaluation

- Evaluate any 5 to 7 cards by choosing the best 5-card hand.
- Categories, strongest to weakest: straight flush, four of a kind, full house,
  flush, straight, three of a kind, two pair, one pair, high card.
- A-2-3-4-5 is a 5-high straight (the wheel).
- Compare category first, then relevant ranks/kickers.
- Equal score means a tie.

### Monte Carlo equity

- Inputs: hole cards, board, opponents (1-9), trials, optional seed.
- Validate inputs; reject impossible deals (not enough cards left).
- For each trial, shuffle the remaining deck, deal any missing board cards, then
  deal 2 cards to each opponent.
- Compare the hero's best score with every opponent's best score.
- Record win (hero beats all), tie (hero ties the best opponent) or lose.
- Equity is the share of the pot: a tie with k opponents sharing the best hand
  is worth `1 / (1 + k)`, otherwise 0.
- Return `win`, `tie`, `lose`, `equity`, `margin_of_error`
  (`sqrt(equity * (1 - equity) / trials)`), `trials` and `street`
  (`preflop`, `flop`, `turn`, `river`).
- Validation and input errors must be clean 400 responses at the HTTP layer.

### Pot odds

- Inputs: `pot_cents > 0` (the pot once the opponent's bet is in) and
  `call_cents > 0` (the extra chips needed to call).
- Required equity: `call / (pot + call)`.
- Worth calling when estimated equity is greater than or equal to required
  equity.

### Hand readout

- Name the current made hand from the known cards (or the starting hand
  preflop, e.g. `Ace-King suited`, `Pocket aces`).
- On the flop and turn, list draws the hero is waiting on with clean outs,
  what card completes them and how many outs: flush draw (9, "another heart"),
  open-ended straight draw (8, the two completing ranks), gutshot straight draw
  (4, the single completing rank), or another straight draw (4 per completing
  rank).
- Board-only draws that do not need a hole card are not hero draws. No draws
  are listed preflop or on the river.

### HTTP API

`POST /api/odds` accepts JSON:

```json
{
  "hole": ["As", "Kd"],
  "board": [],
  "opponents": 1,
  "trials": 20000,
  "pot_cents": 150,
  "call_cents": 50
}
```

`pot_cents` and `call_cents` are optional and must be supplied together. The response includes the equity fields and a `hand` object with the
made hand (`made`) and any draws (`draws`, each with `name`, `outs` and the
card needed, `needs`). When
pot odds were requested it also includes a `pot_odds` object with
`required_equity`, `worth_calling` and the two input amounts. Invalid input
returns HTTP 400 with a readable `detail`.

Default trials: 20,000. Allowed range: 1,000 to 200,000.

## 8. Web pages

Server-rendered Jinja2 pages with a small amount of vanilla JavaScript on the
odds page.

- `/` dashboard: live games first, then recent closed games; links to players,
  stats, odds and guide.
- `/players`: list players and create one.
- `/players/{id}`: player details and stats.
- `/games/new`: create a game.
- `/games/{id}`: game summary, seating, transactions, balance status, settlement
  and lifecycle actions (close, reopen, void, restore, delete).
- `/stats`: player stats table.
- `/odds`: odds form, hand readout and results.
- `/guide`: hand rankings, how to use the odds calculator and how pot odds
  work, in collapsible sections.
- `/export/games.csv` and `/export/backup.json`.
- `/health`: JSON status.

Forms post and redirect on success. Validation failures re-render the page with
a readable message and HTTP 400. The layout is responsive, mobile-friendly and
uses a dark felt-inspired theme.

## 9. Storage and configuration

- Database path: `HOMESTAKES_DB` environment variable, default
  `data/homestakes.db`. Parent directories are created automatically.
- Every connection enables `PRAGMA foreign_keys = ON`; file databases use WAL.
- Schema is created idempotently on startup.
- No secrets are committed. `data/` and `*.db` are ignored.

## 10. Engineering conventions

- Python 3.15, FastAPI, Jinja2, stdlib `sqlite3`, `uv`, `pytest`, `httpx2`,
  `ruff`, `pre-commit`, GitHub Actions.
- Type hints on public functions; small focused modules.
- Tests are written alongside each feature and use a temporary database.
- HTTP tests use FastAPI's `TestClient`.
- Lint and format checks must pass before every commit.
