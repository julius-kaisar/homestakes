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

- [ ] Add `db.py`, `schema.sql`, connection helper with foreign keys and WAL
- [ ] Add player service: create, list, get, validation, duplicate handling
- [ ] Add tests for players and database setup
- [ ] Commit

## M2 — Games and seating

- [ ] Add game create/list/get with blinds and default buy-in validation
- [ ] Add seat/unseat rules and tests (including blocked unseat)
- [ ] Commit

## M3 — Transactions and game summary

- [ ] Add buy-in, cash-out and adjustment recording with validation
- [ ] Add transaction delete and game summary (nets, totals, discrepancy,
      awaiting cash-outs)
- [ ] Add tests for balanced, short, over and edge cases
- [ ] Commit

## M4 — Settlement

- [ ] Add deterministic largest-first settlement algorithm
- [ ] Handle unbalanced games and zero-net players
- [ ] Add tests for 2-4 players, ties, and payment count guarantee
- [ ] Commit

## M5 — Lifecycle and stats

- [ ] Add close (force option), reopen, void, restore, delete game
- [ ] Enforce read-only rules for closed and voided games
- [ ] Add per-player stats across closed non-voided games
- [ ] Add tests
- [ ] Commit

## M6 — Server-rendered web UI

- [ ] Add Jinja2 templates and static CSS with responsive felt theme
- [ ] Dashboard, players, player detail, new game, game detail, stats
- [ ] Wire forms and redirects with friendly validation errors
- [ ] Add page tests
- [ ] Commit

## M7 — Cards and hand evaluator

- [ ] Add card parser with clear validation errors
- [ ] Add 5-7 card evaluator with category, kickers and wheel straight
- [ ] Add tests for every category, kicker comparisons, ties and fuzz check
- [ ] Commit

## M8 — Equity and pot odds API

- [ ] Add Monte Carlo equity with validation and optional seed
- [ ] Add pot-odds calculation
- [ ] Add `POST /api/odds` with clean 400 errors
- [ ] Add seeded range tests and API tests
- [ ] Commit

## M9 — Odds page and exports

- [ ] Build `/odds` page with card inputs, results and pot-odds verdict
- [ ] Add CSV and JSON export endpoints
- [ ] Add tests
- [ ] Commit

## M10 — Polish and publish

- [ ] Add screenshots, finished README, roadmap and deploy/backup notes
- [ ] Verify CI green, tag `v1.0.0`
- [ ] Connect personal GitHub remote and make repository public

## Stretch backlog

- Optional PIN gate for shared networks
- PWA/offline install
- Multi-currency support
- Blind timer
- Bankroll chart
- Docker image
