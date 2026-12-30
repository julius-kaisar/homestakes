import pytest

from homestakes.money import MoneyError, format_money, parse_money


@pytest.mark.parametrize(
    ("text", "cents"),
    [
        ("50", 5000),
        ("0", 0),
        ("0.5", 50),
        ("12.34", 1234),
        ("$1,234.56", 123456),
        ("  -2.25  ", -225),
        ("$ 1,000", 100000),
    ],
)
def test_parse_money_accepts_dollar_amounts(text, cents):
    assert parse_money(text) == cents


def test_parse_money_rejects_sub_cent_amounts():
    with pytest.raises(MoneyError, match="at most two decimal places"):
        parse_money("1.005")


@pytest.mark.parametrize("text", ["", "   ", "$"])
def test_parse_money_requires_an_amount(text):
    with pytest.raises(MoneyError, match="enter an amount"):
        parse_money(text)


@pytest.mark.parametrize("text", ["abc", "12.3.4", "NaN", "Infinity"])
def test_parse_money_rejects_garbage(text):
    with pytest.raises(MoneyError, match="not a valid amount"):
        parse_money(text)


def test_format_money_round_trip():
    assert format_money(parse_money("1,234.56")) == "$1,234.56"
    assert format_money(-225) == "-$2.25"
