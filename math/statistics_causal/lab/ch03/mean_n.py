"""平均數的標準差：獨立時照 √n 縮小，共用一個衝擊時縮到一半就停了。"""
import numpy as np

from common import card_profit, sim, txt

z = card_profit()[2].astype(float)
sd, RHO = z.std(), 0.01


def shocked(g, shape):
    """每一批人共用一個衝擊（例如同一場颱風），占每個人總變異的 1%。"""
    own = (z[g.integers(0, len(z), shape)] - z.mean()) * np.sqrt(1 - RHO)
    return z.mean() + own + g.normal(0, sd * np.sqrt(RHO), (shape[0], 1))


mean = lambda x: x.mean(axis=1)
rows = []
for n in (1, 25, 100, 400, 2_500, 10_000):
    R = 100_000 if n <= 100 else 5_000
    a = sim.draws(lambda g, s: z[g.integers(0, len(z), s)], mean, R, n, seed=6).std()
    b = sim.draws(shocked, mean, R, n, seed=7).std()
    rows.append([f"{n:,}", f"{sd / np.sqrt(n):.2f}", f"{a:.2f}", f"{sd * np.sqrt(RHO + (1 - RHO) / n):.2f}", f"{b:.2f}"])
print(f"一個人的標準差 {sd:.1f}；前三列各重複 100,000 次，後三列 5,000 次")
print(txt.table(rows, ["幾個人平均", "獨立：σ÷√n", "模擬", "共用 1%：公式", "模擬"]))
