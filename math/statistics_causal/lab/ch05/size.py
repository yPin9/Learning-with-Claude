"""母體大小有沒有關係：同樣抽 1,000 人（不重複）。"""
import numpy as np

from common import population, sim, txt

y = population().spend.to_numpy(float)
n, R, rows = 1_000, 4_000, []
for N in (1_100, 2_000, 10_000, 100_000, 600_000):
    pop = y[:N]
    sd = pop.std()
    x = sim.repeat(lambda g: [pop[g.choice(N, n, replace=False)].mean()], R, seed=N)[:, 0]
    f = np.sqrt((N - n) / (N - 1))
    rows.append([f"{N:,}", f"{100 * n / N:.1f}%", f"{f:.3f}", f"{sd / np.sqrt(n) * f:.1f}", f"{x.std():.1f}"])
print(f"每列重複 {R:,} 次")
print(txt.table(rows, ["母體幾人", "抽走的比例", "修正係數", "公式", "模擬"]))
