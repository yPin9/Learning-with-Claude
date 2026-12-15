from decimal import Decimal

import pytest

from tabsplit.ledger import ledger_balances, settle_ledger
from tabsplit.money import Money
from tabsplit.parse import parse_line

RATES = {"JPY": Decimal("0.0067"), "EUR": Decimal("1.08")}


def test_single_currency_ledger():
    exps = [parse_line("alice paid 30.00 USD for alice,bob,carol")]
    assert ledger_balances(exps, "USD", {}) == {"alice": 2000, "bob": -1000, "carol": -1000}


def test_expense_in_other_currency_is_converted_to_base():
    # 3000 JPY × 0.0067 = 20.10 USD
    exps = [parse_line("bob paid 3000 JPY for alice,bob")]
    assert ledger_balances(exps, "USD", RATES) == {"bob": 1005, "alice": -1005}


def test_each_person_settles_in_own_currency():
    exps = [parse_line("alice paid 21.60 USD for bob")]
    [p] = settle_ledger(exps, "USD", RATES, {"bob": "EUR"})
    assert (p.src, p.dst, p.amount) == ("bob", "alice", Money(2160, "USD"))
    assert p.pay == Money(2000, "EUR")  # 21.60 ÷ 1.08 = 20.00
    assert p.receive == Money(2160, "USD")  # alice 沒選幣別 → base


def test_quote_rounds_half_to_even():
    # 1 USD 分（0.01 USD）換 JPY：0.01 ÷ 0.004 = 2.5 → 2（五成雙）
    exps = [parse_line("alice paid 0.01 USD for bob")]
    [p] = settle_ledger(exps, "USD", {"JPY": Decimal("0.004")}, {"bob": "JPY"})
    assert p.pay == Money(2, "JPY")


def test_missing_rate_is_value_error():
    exps = [parse_line("bob paid 3000 JPY for alice,bob")]
    with pytest.raises(ValueError):
        ledger_balances(exps, "USD", {})
