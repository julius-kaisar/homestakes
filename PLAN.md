# Home Stakes — Rebuild Plan

Working agreement: one milestone at a time, tests and lint green before each
commit. Treat `SPEC.md` as the source of truth.

## M0 — Bootstrap and spec

- [x] Create repository skeleton and `pyproject.toml` for Python 3.15
- [x] Add `SPEC.md`, `PLAN.md`, README skeleton, MIT license, `.gitignore`
- [x] Add FastAPI app with `/` placeholder and `/health`
- [x] Add pytest health tests and GitHub Actions CI
- [x] Run `uv sync`, tests, ruff and initial commit

## M1 — Database and players

- [x] Add `db.py`, `schema.sql`, connection helper with foreign keys and WAL
- [x] Add player service: create, list, get, validation, duplicate handling
- [x] Add tests for players and database setup
- [x] Commit

## M2 — Games and seating

- [x] Add game create/list/get with blinds and default buy-in validation
- [x] Add seat/unseat rules and tests (including blocked unseat)
- [x] Commit

## M3 — Transactions and game summary

- [x] Add buy-in, cash-out and adjustment recording with validation
- [x] Add transaction delete and game summary (nets, totals, discrepancy,
      awaiting cash-outs)
- [x] Add tests for balanced, short, over and edge cases
- [x] Commit

## M4 — Settlement

- [x] Add deterministic largest-first settlement algorithm
- [x] Handle unbalanced games and zero-net players
- [x] Add tests for 2-4 players, ties, and payment count guarantee
- [x] Commit

## M5 — Lifecycle and stats

- [x] Add close (force option), reopen, void, restore, delete game
- [x] Enforce read-only rules for closed and voided games
- [x] Add per-player stats across closed non-voided games
- [x] Add tests
- [x] Commit

## M6 — Server-rendered web UI

- [x] Add Jinja2 templates and static CSS with responsive felt theme
- [x] Dashboard, players, player detail, new game, game detail, stats
- [x] Wire forms and redirects with friendly validation errors
- [x] Add page tests
- [x] Commit

## M7 — Cards and hand evaluator

- [x] Add card parser with clear validation errors
- [x] Add 5-7 card evaluator with category, kickers and wheel straight
- [x] Add tests for every category, kicker comparisons, ties and fuzz check
- [x] Commit

## M8 — Equity and pot odds API

- [x] Add Monte Carlo equity with validation and optional seed
- [x] Add pot-odds calculation
- [x] Add `POST /api/odds` with clean 400 errors
- [x] Add seeded range tests and API tests
- [x] Commit

## M9 — Odds page and exports

- [x] Build `/odds` page with card inputs, results and pot-odds verdict
- [x] Add CSV and JSON export endpoints
- [x] Add tests
- [x] Commit

## M10 — Polish and publish

- [x] Add screenshots, finished README, roadmap and deploy/backup notes
- [x] Verify CI green, tag `v1.0.0`
- [x] Connect personal GitHub remote and make repository public

## Stretch backlog

- Visual card picker on the odds page (done in v1.1.0, compact rank + suit
  picker in v1.1.1)
- Optional PIN gate for shared networks
- PWA/offline install
- Multi-currency support
- Blind timer
- Bankroll chart
- Docker image
