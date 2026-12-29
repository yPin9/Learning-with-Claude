"""比值的估計平均會偏一點點：偏多少、修正項該加還是該減。"""
import numpy as np

from common import sim, txt

g, rows = sim.rng(8), []
for n, reps in ((20, 1_000_000), (50, 400_000), (200, 100_000)):
    acc = []
    for c in sim.chunks(reps, n, 4_000_000):
        x, y = g.poisson(1.0, (c, n)), g.poisson(1.1, (c, n))
        mx, my = x.mean(1), y.mean(1)
        ok = mx > 0
        x, y, mx, my = x[ok], y[ok], mx[ok], my[ok]
        sxx, sxy = x.var(axis=1, ddof=1), ((x - mx[:, None]) * (y - my[:, None])).sum(1) / (n - 1)
        bc = (my / mx * sxx - sxy) / (n * mx ** 2)           # 二階項的估計
        acc.append((my / mx, bc))
    r, bc = (np.concatenate(v) for v in zip(*acc))
    rows.append([str(n), f"{1.1 / n:+.4f}", f"{r.mean() - 1.1:+.4f}", f"{(r + bc).mean() - 1.1:+.4f}", f"{(r - bc).mean() - 1.1:+.4f}", f"{r.std() / np.sqrt(len(r)):.4f}", f"{r.std():.2f}"])
print("分子平均 1.1、分母平均 1 的兩組卜瓦松，比值真值 1.1；各做法平均偏掉多少")
print(txt.table(rows, ["每組幾人", "公式說會偏", "不修正", "加上修正項", "減去修正項", "模擬誤差", "一次的晃動"]))
