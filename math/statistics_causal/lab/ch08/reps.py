"""重抽幾次才夠。"""
import numpy as np

from common import sim, spend, txt

y, g = spend(), sim.rng(61)
x = y[g.integers(0, len(y), 400)]
rows = []
for B in (50, 200, 1_000, 10_000):
    sd, lo = [], []
    for _ in range(100 if B < 10_000 else 40):
        d = x[g.integers(0, 400, (B, 400))].mean(axis=1)
        sd.append(d.std(ddof=1)), lo.append(np.quantile(d, 0.025))
    rows.append([f"{B:,}", f"{np.mean(sd):.1f}", f"±{np.std(sd) / np.mean(sd) * 100:.0f}%", f"{np.mean(lo):.0f}", f"±{np.std(lo):.1f}"])
print("同一份 400 人的樣本，換亂數重做：")
print(txt.table(rows, ["重抽次數", "標準誤", "換亂數會跳", "區間下緣", "換亂數會跳（元）"]))
