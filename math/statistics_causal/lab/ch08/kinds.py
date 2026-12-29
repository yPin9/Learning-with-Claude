"""四種做法、三個統計量、三種樣本大小的命中率。"""
import numpy as np
from scipy import stats

from common import est, four, sim, spend, txt

y, g = spend(), sim.rng(31)
F = {"平均": np.mean, "中位數": np.median}
rows = []
for k, f in F.items():
    mu = f(y)
    for n, M in ((20, 3_000), (100, 1_000)):
        hits, low = {}, {}
        for _ in range(M // 100):
            x = y[g.integers(0, len(y), (100, n))]
            iv = four(x, f, 1_000, g)
            if k == "平均":
                m, h = x.mean(axis=1), stats.t.ppf(0.975, n - 1) * x.std(axis=1, ddof=1) / np.sqrt(n)
                iv["t 區間"] = (m - h, m + h)
            for name, (lo, hi) in iv.items():
                hits.setdefault(name, []).append((lo <= mu) & (mu <= hi))
        rows.append([k, str(n)] + [f"{100 * np.mean(hits[c]):.1f}%" if c in hits else "沒有公式" for c in ("t 區間", "標準誤 ±1.96", "百分位", "基本", "BCa")] + [f"±{196 * np.sqrt(.05 * .95 / M):.1f}"])
print(txt.table(rows, ["", "n", "t 區間", "標準誤 ±1.96", "百分位", "基本", "BCa", "模擬誤差"]))
