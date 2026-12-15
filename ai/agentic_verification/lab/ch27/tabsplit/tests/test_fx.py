from decimal import Decimal

from tabsplit.fx import convert
from tabsplit.money import Money


def test_usd_to_jpy():
    assert convert(Money(1000, "USD"), "JPY", Decimal("150")) == Money(1500, "JPY")
