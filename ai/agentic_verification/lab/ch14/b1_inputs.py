"""Ch 14：B1 在輸入空間裡佔多大一塊？用 tabsplit 原本的 allocate 實際跑，數「同權重差 > 1」的比例。

用法：python b1_inputs.py <tabsplit 副本>
"""

import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(sys.argv[1]) / "src"))
from tabsplit.allocate import allocate  # noqa: E402
from tabsplit.money import Money  # noqa: E402


def violates(total: int, n: int) -> bool:
    v = [s.minor for s in allocate(Money(total, "USD"), [1] * n)]
    return max(v) - min(v) > 1


print("人數 | 金額 1..1000 分中違反 A2 的比例 | 整數元 100..10000 分（步長 100）")
for n in range(2, 7):
    a = sum(violates(t, n) for t in range(1, 1001))
    b = sum(violates(t, n) for t in range(100, 10001, 100))
    print(f"  {n}  | {a:4d}/1000 = {a / 10:4.1f}% | {b:3d}/100 = {b}%")
print("tabsplit 自己的 allocate 測試輸入：",
      {f"{t}/{w}": violates(t, len(w)) if len(set(w)) == 1 else "權重不同"
       for t, w in [(900, [1, 1, 1]), (1000, [3, 1]), (1000, [1, 1, 1])]})
