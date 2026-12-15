"""修好 B3、B4 的 convert（假設是 agent 交回來的修法）。拿來和參考實作再對一次。"""

from decimal import ROUND_HALF_EVEN, Decimal, localcontext

from tabsplit.money import EXPONENT, Money


def convert(m: Money, to: str, rate: Decimal) -> Money:
    if m.currency == to:
        return m
    shift = EXPONENT[to] - EXPONENT[m.currency]
    with localcontext() as ctx:
        ctx.prec = 60
        value = Decimal(m.minor) * rate * Decimal(10) ** shift
        return Money(int(value.quantize(Decimal(1), rounding=ROUND_HALF_EVEN)), to)
