"""其他幾種誤讀，各用一次模擬拆。"""
import numpy as np
from scipy import stats

from common import Z, shift, sim, two_sided, txt

g, R = sim.rng(6), 2_000_000
print("[重做一次] 第一次剛好 p ≈ 0.03，第二次也顯著的比例")
rows = []
for pw in (0.05, 0.2, 0.5, 0.8):
    d = 0 if pw == 0.05 else shift(pw)
    p1, p2 = two_sided(g.normal(d, 1, R)), two_sided(g.normal(d, 1, R))
    m = np.abs(p1 - 0.03) < 0.005
    rows.append(["沒有效果" if d == 0 else f"檢定力 {100 * pw:.0f}%", f"{100 * (p2[m] < 0.05).mean():.0f}%"])
z = stats.norm.isf(0.015)
rows.append(["真值剛好等於第一次的估計", f"{100 * (np.abs(g.normal(z, 1, R)) > Z).mean():.0f}%"])
print(txt.table(rows, ["真相", "第二次 p < 0.05"]))

print("[同樣 0.1 個百分點的差距，成功率約 60%]")
rows = []
for n in (2_000, 20_000, 200_000, 2_000_000, 20_000_000):
    se = np.sqrt(2 * 0.6 * 0.4 / n)
    p = two_sided(0.001 / se)
    rows.append([f"{n:,}", f"{100 * (0.001 - Z * se):+.2f}～{100 * (0.001 + Z * se):+.2f}", f"{p:.2g}"])
print(txt.table(rows, ["每組幾人", "95% 區間（百分點）", "p 值"]))

print("[p ＝ 0.30 的兩份報告]")
rows = []
for name, diff, se in (("A：每組 500 人", 3.1, 3.0), ("B：每組 200,000 人", 0.16, 0.155)):
    rows.append([name, f"{diff:+.2f}", f"{diff - Z * se:+.2f}～{diff + Z * se:+.2f}", f"{two_sided(diff / se):.2f}"])
print(txt.table(rows, ["", "差距（百分點）", "95% 區間", "p 值"]))
