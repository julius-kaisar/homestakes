# Home Stakes

**The book for poker night.** A local web app for the money side of a home Texas
Hold'em game: seats, buy-ins, cash-outs, settlement, long-run player stats and a
Monte Carlo odds calculator.

[![CI](https://github.com/julius-kaisar/homestakes/actions/workflows/ci.yml/badge.svg)](https://github.com/julius-kaisar/homestakes/actions/workflows/ci.yml)
![Python](https://img.shields.io/badge/python-3.15-3776AB?logo=python&logoColor=white)
![License](https://img.shields.io/badge/license-MIT-green)

![Home Stakes dashboard](docs/screenshots/dashboard.png)

## Features

### Games and the ledger

- Create a game with label, location, blinds and a default buy-in.
- Seat players (optional seat number; reseating updates the seat) and remove
  players who have no transactions yet.
- Record buy-ins, rebuys, cash-outs and signed adjustments in dollars; every
  amount is stored as integer cents.
- Live balance of total buy-ins, cash-outs, adjustments and discrepancy, plus
  the list of seated players who have not cashed out yet. The table is **short**
  when cash-outs plus adjustments are below buy-ins, and **over** when above.
- Close a game only when it balances (or force-close an unbalanced night),
  reopen it, void it with a reason, restore it, or delete it permanently.
- Closed and voided games are read-only until reopened or restored. Voided
  games keep every row but are excluded from stats.

### Settlement

For a balanced game, Home Stakes matches losers to winners largest-first, with
ties broken by player id. Payments are deterministic, square every player
exactly, and use at most `players - 1` transfers.

### Players and stats

- Roster with unique, case-insensitive names and optional notes.
- Player pages show career stats and results in each closed game.
- Stats across closed, non-voided games: games played, net, best and worst
  night, wins, win rate.

### Odds calculator

- Exact hand evaluator for 5 to 7 cards: every standard category with kickers,
  wheel straights, and ties detected by identical scores.
- Monte Carlo equity against 1 to 9 random opponents from preflop to river,
  with optional seed for repeatable results. Ties split the pot fairly
  (`1 / (1 + k)` for `k` tied opponents).
- Pot-odds check: enter the pot including the opponent's bet and the amount to
  call; required equity is `call / (pot including their bet + call)`. A call is
  worth making when estimated equity is at least that number.
- Hand readout: names your current made hand (for example `Pair of aces`,
  `Nine high`, `Royal flush`) and, on the flop and turn, the draws you are
  waiting on in plain language: `Flush draw — needs another heart (9 outs)`,
  `Open-ended straight draw — needs a 5 or a 10 (8 outs)`,
  `Gutshot straight draw — needs a 10 (4 outs)`. Preflop shows the starting
  hand such as `Ace-King suited` or `Pocket aces`.
- The `/odds` page has a visual card picker: tap a rank and a suit (in either
  order) to deal the next card into your hand, flop, turn or river slots. Cards
  already on the table grey out, filled slots can be tapped to remove a card,
  and the result and hand readout update automatically as soon as the deal is
  valid (preflop, flop, turn or river). Without JavaScript the page falls back
  to a server-rendered form where cards are typed as `As Kd`.
- The `/guide` page covers hand rankings, how to use the calculator and how pot
  odds work.

### Exports

- `GET /export/games.csv` — one summary row per game.
- `GET /export/backup.json` — all tables (`players`, `games`, `game_players`,
  `transactions`) with export timestamp and app version.

### Storage

- SQLite through Python's stdlib `sqlite3`, foreign keys on, WAL mode for file
  databases, schema created idempotently on startup.
- No accounts, no external services, no telemetry. Everything stays on your
  machine.

## Screenshots

| Live game | Closed game and settlement |
| --- | --- |
| ![Live game with ledger and awaiting cash-out](docs/screenshots/game-live.png) | ![Closed balanced game with settlement](docs/screenshots/game-settled.png) |
| **Player stats** | **Players** |
| ![Player stats table](docs/screenshots/stats.png) | ![Players roster](docs/screenshots/players.png) |
| **Odds calculator** | **Guide** |
| ![Odds calculator with made hand, draws and pot odds verdict](docs/screenshots/odds-result.png) | ![Guide with hand rankings and pot odds](docs/screenshots/guide.png) |

## Quick start

Home Stakes needs **Python 3.15** and [uv](https://docs.astral.sh/uv/).

```bash
uv sync
uv run uvicorn homestakes.main:app --reload
```

Open <http://127.0.0.1:8000>. The first run creates `data/homestakes.db`.

Try the flow: add players on `/players`, start a game on `/games/new`, seat
everyone, record buy-ins and cash-outs on the game page, then close the game
once "The table balances." appears. The game page shows who pays whom.

On `/odds`, tap a rank and a suit for each of your two hole cards and the
equity appears immediately; keep picking to add a flop (three cards), then the
turn and river. Under the slots a readout names your made hand and, once the
flop is out, any draws you are waiting on, what card each draw needs and its
outs. Tap any filled slot to take that card back, or "Clear cards" to start
over.

## Configuration

| Variable | Default | Purpose |
| --- | --- | --- |
| `HOMESTAKES_DB` | `data/homestakes.db` | Path to the SQLite database file |

Parent directories are created automatically. Example on PowerShell:

```powershell
$env:HOMESTAKES_DB = "D:\poker\homestakes.db"
uv run uvicorn homestakes.main:app
```

On bash/zsh:

```bash
HOMESTAKES_DB=~/poker/homestakes.db uv run uvicorn homestakes.main:app
```

## Odds API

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

- `hole` — exactly 2 cards. `board` — 0, 3, 4 or 5 cards. Cards are rank then
  suit (`As`, `Td`, `10c`); input is case-insensitive and duplicates are
  rejected across hole and board.
- `opponents` — 1 to 9 (default 1).
- `trials` — 1,000 to 200,000 (default 20,000).
- `seed` — optional integer for repeatable simulations.
- `pot_cents` — optional, the pot including the opponent's bet; positive integer.
- `call_cents` — optional, the extra chips needed to call; positive integer.
  `pot_cents` and `call_cents` must be supplied together.

The response contains `win`, `tie`, `lose`, `equity`, `margin_of_error`
(`sqrt(equity * (1 - equity) / trials)`), `trials` and `street`. It also
includes a `hand` readout: the current made hand (or starting hand preflop) and
any draws with their outs (flop and turn only):

```json
"hand": {
  "made": "Nine high",
  "draws": [
    {"name": "Flush draw", "outs": 9, "needs": "another heart"},
    {"name": "Open-ended straight draw", "outs": 8, "needs": "a 5 or a 10"}
  ]
}
```

When pot odds were requested it also includes:

```json
"pot_odds": {
  "required_equity": 0.25,
  "worth_calling": true,
  "pot_cents": 150,
  "call_cents": 50
}
```

Invalid input returns HTTP 400 with a readable `detail`, for example:

```json
{"detail": "'Zz' is not a card like As or Td"}
```

Interactive API docs are available at `/docs` while the app is running.

## Development

```bash
uv sync --locked
uv run ruff check .
uv run ruff format --check .
uv run pytest
```

Optional pre-commit hooks (ruff lint and format):

```bash
uv run pre-commit install
```

Tests use temporary SQLite databases and FastAPI's `TestClient`; Monte Carlo
tests use fixed seeds. GitHub Actions runs lint, format check and the test suite
on Python 3.15 for every push and pull request.

### Project layout

```text
src/homestakes/
  main.py          FastAPI app, static mount, validation handler
  api.py           POST /api/odds
  web.py           HTML pages and form handlers
  exports.py       CSV and JSON exports
  cards.py         card parsing and the 52-card deck
  evaluator.py     exact 5-7 card hand evaluator
  odds.py          Monte Carlo equity and pot odds
  money.py         dollar <-> cents helpers
  db.py            SQLite connection helpers
  schema.sql       tables, constraints and indexes
  services/        players, games, ledger, settlement, lifecycle, stats
  templates/       Jinja2 pages
  static/          style.css, odds.js
tests/             pytest suite
docs/screenshots/  screenshots used in this README
SPEC.md            product and domain specification
```

## Deploy and backup notes

- Home Stakes is meant for a **trusted local network**. It has no login; do not
  expose it directly to the internet without putting authentication or a
  reverse proxy with TLS in front of it.
- For a shared machine on your LAN, run a single process and point the database
  at a persistent path:

  ```bash
  HOMESTAKES_DB=/srv/homestakes/homestakes.db uv run uvicorn homestakes.main:app --host 0.0.0.0 --port 8000
  ```

- **Backup:** `GET /export/backup.json` is a consistent JSON snapshot of every
  table while the app is running. For a full SQLite backup, stop the app and
  copy the database file (WAL changes are checkpointed on clean shutdown).
- **Restore:** stop the app and replace the database file with your saved copy.
  The JSON export is for safekeeping and analysis; there is no automatic import
  yet.
- There are no secrets in the repository. `data/`, `*.db` and `.env` are
  git-ignored.

## Roadmap

- Optional PIN gate for shared networks
- PWA/offline install
- Multi-currency support
- Blind timer
- Bankroll chart
- Docker image
- JSON backup import

## License

MIT — see [LICENSE](LICENSE).
