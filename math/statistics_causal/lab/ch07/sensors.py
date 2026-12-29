"""長期 50% 的方法，這一次可以是 100%，也可以接近 0。"""
import numpy as np

from common import sim, txt

g = sim.rng(5)
theta = 0.0  # 真正的出餐時刻，放在 0
x = theta + g.uniform(-5, 5, (1_000_000, 2))
lo, hi = x.min(axis=1), x.max(axis=1)
hit, gap = (lo <= theta) & (theta <= hi), hi - lo
print(f"[全部] 真正的時刻落在兩個回報之間：{100 * hit.mean():.1f}%")
rows = [[f"{a:g}～{b:g} 分鐘", f"{100 * ((gap >= a) & (gap < b)).mean():.0f}%", f"{100 * hit[(gap >= a) & (gap < b)].mean():.0f}%"]
        for a, b in ((0, 0.5), (0.5, 1), (1, 2), (2, 4), (4, 5), (5, 10))]
print(txt.table(rows, ["兩個回報相差", "占多少次", "真的在中間"]))
