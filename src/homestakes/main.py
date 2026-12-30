"""FastAPI entry point for Home Stakes."""

from fastapi import FastAPI
from fastapi.responses import HTMLResponse

from . import __version__

app = FastAPI(
    title="Home Stakes",
    description="A ledger and odds calculator for home poker games.",
    version=__version__,
)

_PLACEHOLDER = """<!doctype html>
<html lang="en">
  <head>
    <meta charset="utf-8">
    <meta name="viewport" content="width=device-width, initial-scale=1">
    <title>Home Stakes</title>
  </head>
  <body>
    <h1>Home Stakes</h1>
    <p>The ledger for home poker. The table is being set up.</p>
    <p><a href="/docs">API docs</a> &middot; <a href="/health">Health</a></p>
  </body>
</html>
"""


@app.get("/", response_class=HTMLResponse)
def index() -> str:
    return _PLACEHOLDER


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok", "version": __version__}
