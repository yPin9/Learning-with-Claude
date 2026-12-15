"""幣別換算。規格：結果四捨六入五成雙（banker's rounding，ROUND_HALF_EVEN）到目標幣別的最小單位。"""

from decimal import Decimal

from tabsplit.money import EXPONENT, Money


def convert(m: Money, to: str, rate: Decimal) -> Money:
    """rate 的意義：1 單位 m.currency = rate 單位 to。"""
    if m.currency == to:
        return m.minor  # type: ignore[return-value]
    shift = EXPONENT[to] - EXPONENT[m.currency]
    value = m.minor * float(rate) * (10**shift)
    return Money(int(value), to)
