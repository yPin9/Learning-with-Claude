"""金額表示：一律用「最小貨幣單位」的整數（cents、円），不用 float。"""

from dataclasses import dataclass
from decimal import Decimal, InvalidOperation

# ISO 4217 的小數位數：USD/EUR 有 2 位（cents），JPY 沒有小數，KWD 有 3 位（fils）。
EXPONENT: dict[str, int] = {"USD": 2, "EUR": 2, "JPY": 0, "KWD": 3}
# 範圍限定（規格沒寫，我們加的）：最小單位的整數最多 4300 位。4300 是 Python 預設的
# int<->str 轉換上限（sys.get_int_max_str_digits()），超過的 Money 連 str() 都印不出來。
MAX_MINOR_DIGITS = 4300


@dataclass(frozen=True)
class Money:
    minor: int  # 以最小單位計的整數，例如 USD 12.50 -> 1250
    currency: str

    def __post_init__(self) -> None:
        if self.currency not in EXPONENT:
            raise ValueError(f"unknown currency: {self.currency}")

    def __add__(self, other: "Money") -> "Money":
        if other.currency != self.currency:
            raise ValueError("currency mismatch")
        return Money(self.minor + other.minor, self.currency)

    def __str__(self) -> str:
        exp = EXPONENT[self.currency]
        sign = "-" if self.minor < 0 else ""
        whole, frac = divmod(abs(self.minor), 10**exp)
        body = f"{whole}.{frac:0{exp}d}" if exp else f"{whole}"
        return f"{sign}{body} {self.currency}"


def parse_amount(text: str, currency: str) -> Money:
    """把 "12.50" 這種十進位字串轉成 Money。小數位數超過幣別允許的，必須拒絕。"""
    if currency not in EXPONENT:
        raise ValueError(f"unknown currency: {currency}")
    try:
        d = Decimal(text)
    except InvalidOperation:
        raise ValueError(f"not a number: {text!r}") from None
    exp = EXPONENT[currency]
    if not d.is_finite():
        raise ValueError(f"not a finite number: {text!r}")
    sign, digits, e = d.as_tuple()  # 例：-12.50 -> (1, (1, 2, 5, 0), -2)；這裡 e 一定是整數
    if not isinstance(e, int):  # 上面已排除 NaN／Infinity；這行讓 pyright strict 知道 e 是 int
        raise ValueError(f"not a finite number: {text!r}")
    if not any(digits):  # 0、-0、0.000：值為 0，不受位數上限影響
        return Money(0, currency)
    if d.adjusted() + exp >= MAX_MINOR_DIGITS:  # adjusted() = 最高位數字的十進位指數，不必真的算出整數
        raise ValueError(f"amount too large: {text!r}")
    n = len(digits)
    while digits[n - 1] == 0:  # 去掉係數尾端的 0：1.000 -> 1（指數 -3 -> 0）
        n -= 1
        e += 1
    shift = e + exp  # 換成最小單位要乘的 10 的次方
    if shift < 0:
        raise ValueError(f"too many decimal places for {currency}: {text!r}")
    coeff = int("".join(map(str, digits[:n])))
    minor = coeff * 10**shift
    return Money(-minor if sign else minor, currency)
