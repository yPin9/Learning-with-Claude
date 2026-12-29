"""兩個區間重疊，和差距的區間含不含 0，是兩件事。"""
import numpy as np
from scipy import stats

from common import sim, txt

z, r2 = stats.norm.ppf(0.975), np.sqrt(2)
print(f"[差距要多大（以一組的標準誤為單位）] 差距顯著 {z * r2:.2f}，兩個 95% 區間分開 {2 * z:.2f}")
rows = []
for d in (2.0, 2.8, 3.2, 3.92, 4.5):
    p = 2 * stats.norm.sf(d / r2)
    rows.append([f"{d:.2f}", "重疊" if d < 2 * z else "分開", f"{d - z * r2:+.2f}～{d + z * r2:+.2f}", f"{p:.4f}"])
print(txt.table(rows, ["差幾個標準誤", "兩個區間", "差距的 95% 區間", "p 值"]))
g = sim.rng(3)
a, b = g.normal(0, 1, (2, 1_000_000))
print(f"[沒有差別時] 差距判顯著 {100 * (np.abs(b - a) > z * r2).mean():.1f}%；兩個 95% 區間分開 {100 * (np.abs(b - a) > 2 * z).mean():.2f}%")
d = (z + stats.norm.ppf(0.8)) * r2
print(f"[真的有差、檢定力 80%] 差距判顯著 {100 * (np.abs(b + d - a) > z * r2).mean():.0f}%；兩個 95% 區間分開 {100 * (np.abs(b + d - a) > 2 * z).mean():.0f}%")
c = 2 * stats.norm.cdf(z / r2) - 1
print(f"[想用眼睛比] 各畫 {100 * c:.1f}% 的區間（±{z / r2:.2f} 個標準誤），分不分開才等於 p < 0.05")
