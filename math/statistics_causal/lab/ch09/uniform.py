"""p 值自己的分布：沒有效果時是平的。"""
import numpy as np

from common import shift, sim, two_sided, txt

g, R = sim.rng(4), 1_000_000
rows = []
for name, d in (("沒有效果", 0.0), ("檢定力 20%", shift(0.2)), ("檢定力 50%", shift(0.5)), ("檢定力 80%", shift(0.8))):
    p = two_sided(g.normal(d, 1, R))
    rows.append([name] + [f"{100 * ((p >= a) & (p < b)).mean():.1f}%" for a, b in ((0, 0.01), (0.01, 0.05), (0.05, 0.1), (0.1, 0.5), (0.5, 1.01))])
print(txt.table(rows, ["p 值落在", "< 0.01", "0.01～0.05", "0.05～0.1", "0.1～0.5", "> 0.5"]))
