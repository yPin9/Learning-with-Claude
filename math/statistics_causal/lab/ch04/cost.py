"""猜一個數字，猜錯要付錢。代價的形狀決定該報哪個數字。加 --wrong 會拿平均去應付每一種代價。"""
import sys

import numpy as np

from common import spend, txt

WRONG = "--wrong" in sys.argv
y = spend()
grid = np.arange(0, 2001, 2.0)
cost = {
    "差距的平方": (lambda c: (y - c) ** 2, y.mean(), "平均"),
    "差距本身": (lambda c: np.abs(y - c), np.median(y), "中位數"),
    "少猜一元賠 9、多猜賠 1": (lambda c: np.where(y > c, 9 * (y - c), c - y), np.quantile(y, 0.9), "P90"),
}
rows, bad = [], 0
for k, (f, want, name) in cost.items():
    best = grid[np.argmin([f(c).mean() for c in grid])]
    if WRONG:
        want, name = y.mean(), "平均"
    ok = abs(best - want) <= 3
    bad += not ok
    rows.append([k, f"{best:.0f}", f"{name} {want:.0f}", "ok" if ok else "不符"])
print("每位使用者猜同一個數字 c，把 0～2,000 全部試過，找總代價最小的 c")
print(txt.table(rows, ["代價", "最好的 c", "理論", ""]))
sys.exit(bad > 0)
