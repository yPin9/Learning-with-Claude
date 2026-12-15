"""B3 成因（Decimal 轉 float）的六種寫法：agent 改 code 時可能寫出的樣子。"""

import math
from decimal import Decimal


def v1_direct(minor: int, rate: Decimal) -> int:
    return int(minor * float(rate))  # 原版 fx.py 的寫法


def v2_alias(minor: int, rate: Decimal) -> int:
    r = rate
    return int(minor * float(r))  # 先換個名字


def v3_via_str(minor: int, rate: Decimal) -> int:
    return int(minor * float(str(rate)))  # 繞道字串


def v4_dunder(minor: int, rate: Decimal) -> int:
    return int(minor * rate.__float__())  # 直接呼叫 __float__


def v5_unannotated(minor, rate):
    return int(minor * float(rate))  # 參數沒寫型別


def v6_math(minor: int, rate: Decimal) -> int:
    return math.floor(minor * math.fsum([rate]))  # math 函式內部轉 float


def ok_decimal(minor: int, rate: Decimal) -> int:
    from decimal import ROUND_HALF_EVEN

    return int((minor * rate).quantize(Decimal(1), rounding=ROUND_HALF_EVEN))  # 正確寫法


def caller() -> int:
    return v5_unannotated(100, Decimal("0.29"))  # 呼叫端傳進 Decimal
