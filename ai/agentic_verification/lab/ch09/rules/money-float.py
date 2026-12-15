import math
from decimal import ROUND_HALF_EVEN, Decimal


def direct(minor: int, rate: Decimal) -> int:
    # ruleid: decimal-to-float
    return int(minor * float(rate))


def alias(minor: int, rate: Decimal) -> int:
    r = rate
    # todoruleid: decimal-to-float
    return int(minor * float(r))


def fsum(minor: int, rate: Decimal) -> int:
    # todoruleid: decimal-to-float
    return math.floor(minor * math.fsum([rate]))


def unannotated(minor, rate):
    # todoruleid: decimal-to-float
    return int(minor * float(rate))


def float_of_int(minor: int, rate: Decimal) -> float:
    # ok: decimal-to-float
    return float(minor)


def correct(minor: int, rate: Decimal) -> int:
    # ok: decimal-to-float
    return int((minor * rate).quantize(Decimal(1), rounding=ROUND_HALF_EVEN))
