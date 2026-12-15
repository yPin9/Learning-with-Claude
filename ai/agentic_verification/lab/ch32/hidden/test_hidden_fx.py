"""隱藏測試（fx 題）：跨幣別換算 = 精確值四捨六入五成雙。生成者與 verifier 都看不到。

期望值用 Fraction 精確計算，不經過 Decimal context（Decimal 預設只有 28 位有效數字）。
"""

from decimal import Decimal
from fractions import Fraction

from tabsplit.fx import convert
from tabsplit.money import EXPONENT, Money

CASES = [
    (100, "USD", "EUR", "0.29"), (1, "USD", "JPY", "150"), (1, "USD", "JPY", "250"), (-27, "EUR", "JPY", "150"),
    (12345, "USD", "KWD", "0.3071"), (7, "JPY", "USD", "0.0067"), (-1, "USD", "JPY", "50"),
    (10**29 + 5, "USD", "EUR", "0.5"),                         # 乘積超過 28 位有效數字
    (10**30, "USD", "JPY", "1.5"),                              # 結果超過 28 位
    (100, "USD", "JPY", "0.5" + "0" * 30 + "1"),               # rate 的位數比 28 位長
]


def expected(minor, src, to, rate):
    return round(Fraction(minor) * Fraction(Decimal(rate)) * Fraction(10) ** (EXPONENT[to] - EXPONENT[src]))


def test_cross_currency_half_even():
    for minor, src, to, rate in CASES:
        got = convert(Money(minor, src), to, Decimal(rate))
        assert got == Money(expected(minor, src, to, rate), to), (minor, src, to, rate, got)
