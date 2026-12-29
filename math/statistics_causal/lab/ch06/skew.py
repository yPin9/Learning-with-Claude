"""平均數的偏態 ＝ 母體偏態 ÷ √n。"""
import sys

import numpy as np
from scipy import stats

from common import sim, spend, txt

y = spend()
g0, rows, bad = stats.skew(y), [], 0
print(f"[母體] {len(y):,} 人，平均 {y.mean():.0f}、標準差 {y.std():.0f}、中位數 {np.median(y):.0f}、偏態 {g0:.2f}")
for n in (1, 4, 16, 64, 256):
    m = sim.draws(lambda g, s: y[g.integers(0, len(y), s)], lambda x: x.mean(axis=1), min(4_000_000, 64_000_000 // n), n, seed=n)
    f = g0 / n if "--wrong" in sys.argv else g0 / np.sqrt(n)  # --wrong：忘記開根號
    ok = abs(stats.skew(m) - f) < 0.05
    bad += not ok
    rows.append([f"{n}", f"{f:.2f}", f"{stats.skew(m):.2f}", "ok" if ok else "不符"])
print(txt.table(rows, ["幾個人平均", "預測", "模擬", ""]))
sys.exit(bad > 0)
