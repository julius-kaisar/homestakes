# Home Stakes

The book for poker night: a home poker ledger and Texas Hold'em odds calculator.

> Status: early rebuild. Milestone 7 (card parser and hand evaluator) is complete.

## Planned features

- **Games:** seat players, record buy-ins, rebuys, cash-outs and adjustments,
  check that the table balances, and settle who pays whom.
- **Players:** long-run results and stats across closed games.
- **Odds:** Monte Carlo equity against 1-9 random opponents and a pot-odds
  check.

## Development

Python 3.15 is managed with [uv](https://docs.astral.sh/uv/).

```bash
uv sync
uv run uvicorn homestakes.main:app --reload
uv run pytest
uv run ruff check .
```

Open <http://localhost:8000> or <http://localhost:8000/health>.

## Docs

- [SPEC.md](SPEC.md): product and domain rules
- [PLAN.md](PLAN.md): milestone checklist

## License

MIT
