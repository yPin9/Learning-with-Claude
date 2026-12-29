"""看 k 個指標，至少一個誤報的機會；指標彼此相關時會少一點，但平均個數不變。"""
import numpy as np

from common import Z, sim, txt

g, R, rows = sim.rng(2), 200_000, []
for k in (1, 2, 5, 10, 20, 50):
    row = [str(k), f"{k * 0.05:.2f}", f"{100 * (1 - 0.95 ** k):.0f}%"]
    for rho in (0.0, 0.5, 0.9):
        z = np.sqrt(rho) * g.standard_normal((R, 1), dtype=np.float32) + np.sqrt(1 - rho) * g.standard_normal((R, k), dtype=np.float32)
        hit = np.abs(z) > Z
        row.append(f"{100 * hit.any(axis=1).mean():.0f}%")
    rows.append(row + [f"{hit.sum(axis=1).mean():.2f}"])
print(txt.table(rows, ["指標數", "平均誤報幾個", "1−0.95ᵏ", "模擬：獨立", "相關 0.5", "相關 0.9", "相關 0.9 時平均幾個"]))
