"""幣別換算。規格：結果四捨六入五成雙（banker's rounding，ROUND_HALF_EVEN）到目標幣別的最小單位。"""

from decimal import Decimal
from fractions import Fraction

from tabsplit.money import EXPONENT, Money


def convert(m: Money, to: str, rate: Decimal) -> Money:
    """rate 的意義：1 單位 m.currency = rate 單位 to。"""
    if m.currency == to:
        return m
    shift = EXPONENT[to] - EXPONENT[m.currency]
    if not rate.is_finite():  # 規格沒寫；NaN／Infinity 的匯率我們選擇拒絕
        raise ValueError(f"rate must be finite: {rate}")
    # Fraction 是精確的有理數，沒有精度上限；round() 對 Fraction 是五成雙（ROUND_HALF_EVEN）
    exact = Fraction(m.minor) * Fraction(rate) * Fraction(10) ** shift
    return Money(round(exact), to)
