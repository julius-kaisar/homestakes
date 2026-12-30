"""Jinja2 template environment shared by the HTML routes."""

from __future__ import annotations

from pathlib import Path

from fastapi.templating import Jinja2Templates

from homestakes.money import format_money

TEMPLATES_DIR = Path(__file__).parent / "templates"

templates = Jinja2Templates(directory=str(TEMPLATES_DIR))
templates.env.filters["money"] = format_money


def percent(value: float, digits: int = 1) -> str:
    """Format a 0..1 ratio as a percentage string."""
    return f"{value * 100:.{digits}f}%"


templates.env.filters["percent"] = percent
