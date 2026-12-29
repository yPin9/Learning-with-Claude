"""鐘形曲線的面積，以及用它重算 Ch 0 的三個機率。"""
import numpy as np
from scipy import stats

from common import sim, txt

print("[面積] 離中心幾個標準差以內：" + "、".join(f"{k:g} 個 {100 * (1 - 2 * stats.norm.sf(k)):.1f}%" for k in (1, 1.96, 2, 3)))
g, N, P = sim.rng(0), 200, 0.60
people = np.abs(g.binomial(N, P, 20_000) - g.binomial(N, P, 20_000))
se = 100 * np.sqrt(2 * P * (1 - P) / N)
rows = [[f"{c} 個百分點以上", f"{c - 0.25:.2f} ÷ {se:.2f} = {(c - 0.25) / se:.2f}", f"{200 * stats.norm.sf((c - 0.25) / se):.1f}%", f"{100 * (people >= 2 * c).mean():.1f}%"] for c in (3, 5, 10)]
print(txt.table(rows, ["兩組差", "換成幾個標準誤", "鐘形面積", "Ch 0 的模擬"]))
