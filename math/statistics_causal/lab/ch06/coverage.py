"""消費金額的 95% t 區間，實際上命中幾成。"""
import numpy as np
from scipy import stats

from common import est, misses, spend, txt

y = spend()
g0, need = stats.skew(y), round(355 * stats.skew(y) ** 2)
one = y[np.random.default_rng(0).integers(0, len(y), 50)]
e = est.mean(one)
h = stats.t.ppf(0.975, 49) * one.std(ddof=1) / np.sqrt(50)
print(f"[對答案] 50 人：自己算 {one.mean() - h:.1f}～{one.mean() + h:.1f}，est.mean {e.lo:.1f}～{e.hi:.1f}")
rows = []
for n in (10, 20, 50, 200, 1_000, need):
    R = min(100_000, 60_000_000 // n)
    lo, hi, _ = misses(lambda g, s: y[g.integers(0, len(y), s)], y.mean(), n, R, seed=n)
    rows.append([f"{n:,}", f"{100 * (1 - lo - hi):.1f}%", f"{100 * lo:.1f}%", f"{100 * hi:.1f}%", f"±{196 * np.sqrt(0.95 * 0.05 / R):.1f}"])
print(txt.table(rows, ["幾人", "命中", "漏：整段太低", "漏：整段太高", "模擬誤差"]))
print(f"  最後一列的人數 ＝ 355 × 偏態² ＝ 355 × {g0:.2f}²")
x = y[np.random.default_rng(1).integers(0, len(y), (50_000, 20))]
m, s = x.mean(axis=1), x.std(axis=1, ddof=1)
low = m < np.quantile(m, 0.1)
top = m > np.quantile(m, 0.9)
print(f"[為什麼不對稱] 20 人的樣本：平均最低的一成，s 平均 {s[low].mean():.0f}；最高的一成，s 平均 {s[top].mean():.0f}；兩者相關 {np.corrcoef(m, s)[0, 1]:.2f}")
