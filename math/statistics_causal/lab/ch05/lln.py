"""大數法則：三個人各自一直抽下去，累積平均往哪裡走。"""
import numpy as np

from common import population, sim, txt

y = population().spend.to_numpy(float)
at = [10, 100, 1_000, 10_000, 100_000, 1_000_000]
g, rows = sim.rng(3), []
runs = [np.cumsum(y[g.integers(0, len(y), at[-1])]) for _ in range(3)]
for n in at:
    rows.append([f"{n:,}"] + [f"{r[n - 1] / n:.0f}" for r in runs] + [f"{y.std() / np.sqrt(n):.0f}", f"{max(abs(r[n - 1] - n * y.mean()) for r in runs):,.0f}"])
print(f"母體平均 {y.mean():.0f}")
print(txt.table(rows, ["抽到第幾人", "甲", "乙", "丙", "標準誤", "總額離期望最多差"]))
