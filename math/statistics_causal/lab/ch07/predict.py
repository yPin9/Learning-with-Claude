"""平均在哪裡，和下一個會是多少。"""
import numpy as np
from scipy import stats

from common import sim, spend, txt

g = sim.rng(11)
mu, sd, n, R = 34.0, 1.5, 26, 200_000  # 每週總單量（萬單），本章設定
x, nxt = g.normal(mu, sd, (R, n)), g.normal(mu, sd, R)
m, s, q = x.mean(axis=1), x.std(axis=1, ddof=1), stats.t.ppf(0.975, n - 1)
rows = []
for name, h in (("信賴區間 s/√n", q * s / np.sqrt(n)), ("預測區間 s·√(1＋1/n)", q * s * np.sqrt(1 + 1 / n))):
    rows.append([name, f"{m[0] - h[0]:.1f}～{m[0] + h[0]:.1f}", f"{100 * (np.abs(m - mu) <= h).mean():.0f}%", f"{100 * (np.abs(nxt - m) <= h).mean():.0f}%"])
print("[每週總單量] 看過 26 週（萬單）")
print(txt.table(rows, ["", "這一次", "蓋到長期平均", "蓋到下一週"]))
y = spend()
s1 = y[g.integers(0, len(y), 400)]
h = stats.t.ppf(0.975, 399) * s1.std(ddof=1) * np.sqrt(1 + 1 / 400)
a, b = np.quantile(s1, [0.025, 0.975])
rows = [["照公式", f"{s1.mean() - h:,.0f}～{s1.mean() + h:,.0f}"], ["直接用分位數", f"{a:,.0f}～{b:,.0f}"]]
for r, (l, u) in zip(rows, ((s1.mean() - h, s1.mean() + h), (a, b))):
    r += [f"{100 * (y < l).mean():.1f}%", f"{100 * (y > u).mean():.1f}%"]
print("[下一位使用者的兩週消費] 看過 400 人")
print(txt.table(rows, ["", "95% 範圍（NT$）", "落在下面", "落在上面"]))
