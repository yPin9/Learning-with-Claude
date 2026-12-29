"""抽樣分布：同一個母體抽很多次，看平均數晃多少。"""
import sys

import numpy as np

from common import est, population, sim, txt

y = population().spend.to_numpy(float)
mu, sd = y.mean(), y.std()
print(f"[母體] {len(y):,} 人，四週消費平均 {mu:.0f}、標準差 {sd:.0f}、中位數 {np.median(y):.0f}、沒下單的 {100 * (y == 0).mean():.0f}%")
one = y[sim.rng(1).integers(0, len(y), 1_000)]
s = np.sqrt(((one - one.mean()) ** 2).sum() / (len(one) - 1))
print(f"[抽一次] 1,000 人：平均 {one.mean():.0f}、標準差 {s:.0f}、標準誤 {s:.0f} ÷ √1000 = {s / np.sqrt(1_000):.1f}（est.mean 給 {est.mean(one).se:.1f}）")
draw = lambda g, shape: y[g.integers(0, len(y), shape)]
mean = lambda x: x.mean(axis=1)
xb = sim.draws(draw, mean, 20_000, 1_000, seed=2)
print("[抽兩萬次] 每次 1,000 人，兩萬個平均數的分布")
print(txt.hist(xb, bins=13, lo=mu - 97.5, hi=mu + 97.5, fmt="{:>5.0f}", mark={"母體平均": mu}))
rows, bad = [], 0
for n in (250, 1_000, 4_000, 16_000):
    x = sim.draws(draw, mean, 5_000, n, seed=n)
    f = sd / n if "--wrong" in sys.argv else sd / np.sqrt(n)  # --wrong：忘記開根號
    ok = abs(x.std() / f - 1) < 0.05
    bad += not ok
    rows.append([f"{n:,}", f"{x.mean():.0f}", f"{f:.1f}", f"{x.std():.1f}", "ok" if ok else "不符"])
print(f"[公式對模擬] σ = {sd:.0f}，每列重複 5,000 次")
print(txt.table(rows, ["每次抽幾人", "平均數的平均", "公式 σ÷√n", "模擬的標準差", ""]))
sys.exit(bad > 0)
