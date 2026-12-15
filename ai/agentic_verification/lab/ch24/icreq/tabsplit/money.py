"""金額表示：一律用「最小貨幣單位」的整數（cents、円），不用 float。"""

from dataclasses import dataclass
from decimal import Decimal, InvalidOperation

import icontract

# ISO 4217 的小數位數：USD/EUR 有 2 位（cents），JPY 沒有小數，KWD 有 3 位（fils）。
EXPONENT: dict[str, int] = {"USD": 2, "EUR": 2, "JPY": 0, "KWD": 3}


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


def _exact(text: str, currency: str, result: Money) -> bool:
    """結果換回十進位必須和輸入完全相等：多出來的小數不能被截掉（規格：必須拒絕）。"""
    return Decimal(result.minor).scaleb(-EXPONENT[currency]) == Decimal(text)


@icontract.ensure(lambda currency, result: result.currency == currency, "幣別照輸入")
@icontract.ensure(lambda text, currency, result: _exact(text, currency, result), "數值必須完全保留")
def parse_amount(text: str, currency: str) -> Money:
    """把 "12.50" 這種十進位字串轉成 Money。小數位數超過幣別允許的，必須拒絕。"""
    if currency not in EXPONENT:
        raise ValueError(f"unknown currency: {currency}")
    try:
        d = Decimal(text)
    except InvalidOperation:
        raise ValueError(f"not a number: {text!r}") from None
    exp = EXPONENT[currency]
    scaled = d * (10**exp)
    return Money(int(scaled), currency)
