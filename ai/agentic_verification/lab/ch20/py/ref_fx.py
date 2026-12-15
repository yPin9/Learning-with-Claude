"""fx.convert 的參考實作（reference implementation）：慢、笨、照規格逐字翻。

規格（tabsplit/fx.py 的 docstring）：結果四捨六入五成雙（ROUND_HALF_EVEN）到目標幣別的最小單位；
rate 的意義是 1 單位來源幣別 = rate 單位目標幣別。

刻意的設計：
- 不 import tabsplit 的任何東西（連 EXPONENT 表都自己抄一份 ISO 4217），避免和受測實作同源。
- 全程 Decimal；乘法在「不准不精確」的 context 裡做，算不精確就丟例外，而不是默默捨入。
- 只在最後一步捨入一次，捨入模式寫死 ROUND_HALF_EVEN。
"""

from decimal import ROUND_HALF_EVEN, Decimal, Inexact, localcontext

ISO4217_MINOR_UNITS = {"USD": 2, "EUR": 2, "JPY": 0, "KWD": 3}


def ref_convert(minor: int, frm: str, to: str, rate: Decimal) -> int:
    shift = ISO4217_MINOR_UNITS[to] - ISO4217_MINOR_UNITS[frm]
    with localcontext() as ctx:
        ctx.prec = 100              # 夠大：本課的輸入最多二十幾位數
        ctx.traps[Inexact] = True   # 乘法若需要捨入就丟例外：參考實作自己證明「中間值是精確的」
        exact = Decimal(minor) * rate * Decimal(10) ** shift
    with localcontext() as ctx:     # 捨入也要在寬的 context 裡做：預設 context 只有 28 位，超過會丟 InvalidOperation
        ctx.prec = 100
        return int(exact.quantize(Decimal(1), rounding=ROUND_HALF_EVEN))


def ref_convert_half_up(minor: int, frm: str, to: str, rate: Decimal) -> int:
    """一個寫錯的參考實作：作者把「四捨六入五成雙」讀成了「四捨五入」。第 5 節用它示範『錯的是參考那一邊』。"""
    from decimal import ROUND_HALF_UP
    shift = ISO4217_MINOR_UNITS[to] - ISO4217_MINOR_UNITS[frm]
    with localcontext() as ctx:
        ctx.prec = 100
        exact = Decimal(minor) * rate * Decimal(10) ** shift
        return int(exact.quantize(Decimal(1), rounding=ROUND_HALF_UP))
