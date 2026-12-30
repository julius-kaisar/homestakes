"""Money helpers: integer cents in, formatted dollars out."""

from __future__ import annotations

from decimal import Decimal, InvalidOperation


class MoneyError(ValueError):
    """Raised when a money string cannot be parsed."""


def format_money(cents: int) -> str:
    """Format integer cents as a dollar amount."""
    sign = "-" if cents < 0 else ""
    return f"{sign}${abs(cents) / 100:,.2f}"


def parse_money(text: str) -> int:
    """Parse a dollar amount like '12.50' or '$1,200' into integer cents."""
    cleaned = text.strip().replace("$", "").replace(",", "")
    if not cleaned:
        raise MoneyError("enter an amount")
    try:
        value = Decimal(cleaned)
    except InvalidOperation as exc:
        raise MoneyError(f"{text.strip()!r} is not a valid amount") from exc
    if not value.is_finite():
        raise MoneyError(f"{text.strip()!r} is not a valid amount")
    cents = value * 100
    if cents != cents.to_integral_value():
        raise MoneyError("amounts can have at most two decimal places")
    return int(cents)
