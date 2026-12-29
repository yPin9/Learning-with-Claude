"""事後檢定力：把這次的估計當成真值再算一次檢定力，只是把 p 值換一種寫法。"""
import numpy as np
from scipy import stats

from common import Z, experiments, orders_pmf, sim, txt

obs = lambda z: stats.norm.sf(Z - np.abs(z)) + stats.norm.cdf(-Z - np.abs(z))  # noqa: E731
rows = [[f"{p:g}", f"{stats.norm.isf(p / 2):.2f}", f"{100 * obs(stats.norm.isf(p / 2)):.0f}%"] for p in (0.001, 0.01, 0.05, 0.10, 0.20, 0.34, 0.60, 0.90)]
print(txt.table(rows, ["p 值", "z", "事後檢定力"]))
k, p0, p1 = orders_pmf()
g = sim.rng(5)
print("[同一個設計做 100,000 次] 事後檢定力會落在哪裡（中間八成）")
out = []
for n in (2_000, 20_000):
    d, se = experiments(k, p0, p1, n, 100_000, g)
    z = d / se
    lo, hi = np.quantile(obs(z), [0.1, 0.9])
    miss = np.abs(z) < Z
    out.append([f"{n:,}", f"{100 * (~miss).mean():.0f}%", f"{100 * lo:.0f}%～{100 * hi:.0f}%", f"{100 * obs(z[miss]).max():.0f}%"])
print(txt.table(out, ["每組幾人", "真正的檢定力", "事後檢定力", "不顯著時最高"]))
