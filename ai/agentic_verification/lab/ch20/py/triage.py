"""差異分流：大量隨機輸入跑差分，把每個不一致依「根因」歸類，而不是只看第一個反例。

用法：python triage.py <實作模組> <參考函式> [樣本數]
  實作模組：tabsplit.fx（原版）或 fx_fixed（修好的版本）
  參考函式：ref_convert（五成雙）或 ref_convert_half_up（寫錯的參考）
固定 seed=20，每次輸出相同。
"""

import importlib
import random
import sys
from collections import Counter
from decimal import ROUND_HALF_EVEN, Decimal, localcontext

import ref_fx
from tabsplit.money import Money

impl = importlib.import_module(sys.argv[1]).convert
ref = getattr(ref_fx, sys.argv[2])
N = int(sys.argv[3]) if len(sys.argv) > 3 else 20000
CUR = ["USD", "EUR", "JPY", "KWD"]
rng = random.Random(20)


def exact(minor: int, frm: str, to: str, rate: Decimal) -> Decimal:
    with localcontext() as ctx:
        ctx.prec = 100
        return Decimal(minor) * rate * Decimal(10) ** (ref_fx.ISO4217_MINOR_UNITS[to] - ref_fx.ISO4217_MINOR_UNITS[frm])


def classify(minor: int, frm: str, to: str, rate: Decimal, got: object, want: int) -> str:
    if not isinstance(got, Money):
        return f"A 回傳型別不是 Money（{type(got).__name__}）"
    if frm == to and rate != 1:
        return "B 規格沒定義：同幣別、rate 卻不是 1"
    e = exact(minor, frm, to, rate)
    if e - e.to_integral_value(rounding="ROUND_FLOOR") == Decimal("0.5"):
        return "C 剛好 .5 的平手（tie）"
    if got.minor == int(e):                       # int() = 向零截斷
        return "D 向零截斷（規格要五成雙）"
    small = abs(e) < 2**53
    return "E 浮點誤差：連向零截斷的值都不對" + ("（|精確值| < 2^53）" if small else "（|精確值| ≥ 2^53）")


groups: Counter[str] = Counter()
example: dict[str, tuple] = {}
same = 0
for _ in range(N):
    minor = rng.randint(-10**6, 10**6) if rng.random() < 0.9 else rng.randint(-10**15, 10**15)
    frm, to = rng.choice(CUR), rng.choice(CUR)
    rate = Decimal(rng.randint(1, 10**8)) / 10**4 if rng.random() < 0.7 else Decimal(rng.randint(1, 200)) / 4
    same += frm == to
    got = impl(Money(minor, frm), to, rate)
    want = ref(minor, frm, to, rate)
    if got == Money(want, to):
        continue
    k = classify(minor, frm, to, rate, got, want)
    groups[k] += 1
    example.setdefault(k, (minor, frm, to, rate, got, want))

print(f"{N} 筆輸入（同幣別 {same} 筆），不一致 {sum(groups.values())} 筆")
for k, n in sorted(groups.items()):
    minor, frm, to, rate, got, want = example[k]
    print(f"  {n:6d}  {k}")
    print(f"          例：{minor} {frm} -> {to} @ {rate}：實作 {got!r}，參考 {want}，精確值 {exact(minor, frm, to, rate)}")
