"""回答 Ch 0：兩組各 200 人、成功率都是 60%，差距的分布有多寬？"""
import numpy as np

from common import sim

N, P = 200, 0.60
one = np.sqrt(P * (1 - P) / N)
print(f"一組的標準誤 √(0.6×0.4÷200) = {100 * one:.2f} 個百分點")
print(f"兩組相減     √(2×0.6×0.4÷200) = {100 * np.sqrt(2) * one:.2f} 個百分點")
g = sim.rng(0)
gap = 100 * (g.binomial(N, P, 20_000) - g.binomial(N, P, 20_000)) / N
print(f"Ch 0 那兩萬次的標準差          {gap.std():.2f} 個百分點")
