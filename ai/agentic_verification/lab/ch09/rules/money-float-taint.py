import math
from decimal import ROUND_HALF_EVEN, Decimal


def direct(minor: int, rate: Decimal) -> int:
    # ruleid: decimal-flows-to-float
    return int(minor * float(rate))


def alias(minor: int, rate: Decimal) -> int:
    r = rate
    # ruleid: decimal-flows-to-float
    return int(minor * float(r))


def fsum(minor: int, rate: Decimal) -> int:
    # ruleid: decimal-flows-to-float
    return math.floor(minor * math.fsum([rate]))


def unannotated(minor, rate):
    # todoruleid: decimal-flows-to-float
    return int(minor * float(rate))


def float_of_int(minor: int, rate: Decimal) -> float:
    # ok: decimal-flows-to-float
    return float(minor)


def correct(minor: int, rate: Decimal) -> int:
    # ok: decimal-flows-to-float
    return int((minor * rate).quantize(Decimal(1), rounding=ROUND_HALF_EVEN))
