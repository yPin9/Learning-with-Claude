"""除以 n 還是 n−1，以及小樣本的標準差有多不可靠。"""
import numpy as np

from common import population, sim, txt

y = population().spend.to_numpy(float)
v, rows = y.var(), []
for n in (2, 5, 10, 30, 100, 1_000):
    a = sim.draws(lambda g, s: y[g.integers(0, len(y), s)], lambda x: x.var(axis=1), 400_000 if n <= 30 else 20_000_000 // n, n, seed=n)
    b = a * n / (n - 1)
    rows.append([f"{n:,}", f"{a.mean() / v:.2f}", f"{(n - 1) / n:.2f}", f"{b.mean() / v:.2f}", f"{100 * (b < v).mean():.0f}%", f"{np.median(np.sqrt(b)) / np.sqrt(v):.2f}"])
print("母體的變異數當作 1")
print(txt.table(rows, ["幾人", "除以 n", "預測 (n−1)÷n", "除以 n−1", "s² 低於 σ² 的機會", "s÷σ 的中位數"]))
