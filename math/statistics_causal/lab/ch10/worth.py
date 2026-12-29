"""80% 不是自然常數：用「平均每個點子賺多少」挑人數。效果與成本的單位都是每人單數 ×1,000。"""
import numpy as np

from common import Z, sim, txt

SD, SPREAD, COST = 1.435, 20.0, 5.0  # σ；點子真正效果的散布（平均 0）；上線與維護成本折成的單數
g, R = sim.rng(7), 2_000_000
tau = g.normal(0, SPREAD, R)
print(f"點子的真正效果：平均 0、標準差 {SPREAD:.0f}；上線成本等於 {COST:.0f}。{R:,} 個點子的平均淨賺")
print(f"  全部上線 {np.mean(tau - COST):+.1f}　全部不做 +0.0　什麼都知道 {np.mean(np.maximum(tau - COST, 0)):+.1f}")
rows = []
for n in (500, 2_000, 5_000, 20_000, 80_000):
    se = 1_000 * SD * np.sqrt(2 / n)
    x = tau + g.normal(0, se, R)
    keep = SPREAD ** 2 / (SPREAD ** 2 + se ** 2)  # 估計值該打幾折（收縮，Ch 27）
    rows.append([f"{n:,}", f"{se:.0f}", f"{keep:.2f}"] + [f"{np.mean(np.where(rule, tau - COST, 0)):+.1f}" for rule in (x / se > Z, x > COST, keep * x > COST)])
print(txt.table(rows, ["每組幾人", "標準誤", "打幾折", "p < 0.05 才上", "估計值大於成本就上", "打折後大於成本才上"]))
