"""兩組相減時，偏態會互相抵銷，前提是兩組一樣大。"""
import numpy as np
from scipy import stats

from common import sim, spend, txt

y = spend()
rows = []
for a, b in ((100, 100), (180, 20), (1_000, 1_000), (1_800, 200)):
    def one(x):
        A, B = x[:, :a], x[:, a:]
        va, vb = A.var(axis=1, ddof=1) / a, B.var(axis=1, ddof=1) / b
        t = (B.mean(axis=1) - A.mean(axis=1)) / np.sqrt(va + vb)
        q = stats.t.ppf(0.975, (va + vb) ** 2 / (va ** 2 / (a - 1) + vb ** 2 / (b - 1)))  # 和 est.diff 相同的自由度
        return np.array([t < -q, t > q, B.mean(axis=1) - A.mean(axis=1)])
    lo, hi, d = sim.draws(lambda g, s: y[g.integers(0, len(y), s)], one, 40_000, a + b, seed=a)
    z = (d - d.mean()) / d.std()
    rows.append([f"{a:,}／{b:,}", f"{round((z ** 3).mean(), 2) + 0.0:.2f}", f"{100 * lo.mean():.1f}%", f"{100 * hi.mean():.1f}%", f"{100 * (lo + hi).mean():.1f}%"])
print("兩組來自同一個母體（沒有效果），每列 40,000 次；應該兩邊各 2.5%、合計 5%")
print(txt.table(rows, ["對照／新版人數", "差距的偏態", "誤報新版較差", "誤報新版較好", "合計"]))
