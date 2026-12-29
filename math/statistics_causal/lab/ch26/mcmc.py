"""Metropolis：不會算面積，也能照著後驗抽樣。--wrong 只記「有搬家」的那幾次，忘了留在原地也要記一筆。"""
import math
import sys

import numpy as np

from common import posterior, sim, txt

WRONG = "--wrong" in sys.argv
M, S = -2.0, math.hypot(0.35, 0.45)  # 先驗：對數勝算是常態


def score(t):
    """log(先驗 × 概似)，三單遲到兩單。常數可以丟掉。"""
    return -0.5 * ((t - M) / S) ** 2 + 2 * t - 3 * math.log1p(math.exp(t))


def metropolis(start, step, n, g):
    t, s, out = start, score(start), []
    jump, luck = step * g.normal(size=n), np.log(g.random(n))
    for j, u in zip(jump.tolist(), luck.tolist()):
        new = t + j
        s_new = score(new)
        moved = u < s_new - s          # 比較高一定去；比較低，照高度的比例決定去不去
        if moved:
            t, s = new, s_new
        if moved or not WRONG:
            out.append(t)
    return np.array(out)


late = lambda t: 1 / (1 + np.exp(-t))
grid = np.linspace(-8, 6, 100_001)
w = posterior(grid, 1, np.exp([score(t) for t in grid]))
c, truth = np.cumsum(w), late(grid) @ w
sd = math.sqrt((late(grid) - truth) ** 2 @ w)
g = sim.rng(5)
x = late(metropolis(-2.0, 1.5, 200_000, g)[1_000:])
cut = [late(grid[np.searchsorted(c, v)]) for v in (0.025, 0.1, 0.9, 0.975)]
print(f"[同一家店] 格點 {truth:.1%}（{cut[0]:.1%}～{cut[3]:.1%}）；Metropolis {x.mean():.1%}（{np.quantile(x, .025):.1%}～{np.quantile(x, .975):.1%}）")
out = np.mean((x < cut[1]) | (x > cut[2]))
ok = abs(x.mean() - truth) < 0.005 and abs(out - 0.2) < 0.01
print(f"  落在最低一成或最高一成的：應該 20.0%，抽到 {out:.1%}　{'ok' if ok else '不合'}")
if WRONG:
    sys.exit(not ok)

a, b = late(metropolis(5.0, 0.3, 400, sim.rng(1))), late(metropolis(-7.0, 0.3, 400, sim.rng(2)))
print("[從很離譜的地方出發，前 400 步] 縱軸是遲到率 %，每欄取 5 步平均")
print(txt.line({"a": 100 * a, "b": 100 * b}, rows=7, cols=80, fmt="{:>4.0f}"))
print(f"  a 的平均：400 步全算 {a.mean():.1%}，丟掉前 100 步 {a[100:].mean():.1%}")
rows = []
for step in (0.02, 0.3, 1.5, 40):
    runs = [late(metropolis(-2.0, step, 5_000, g)) for _ in range(40)]
    means = np.array([r.mean() for r in runs])
    acc = np.mean([np.mean(np.diff(r) != 0) for r in runs])
    rmse = math.sqrt(np.mean((means - truth) ** 2))
    rows.append([step, f"{acc:.0%}", f"{means.min():.1%}～{means.max():.1%}", f"{100 * rmse:.2f}", f"{min(5_000, (sd / rmse) ** 2):,.0f}"])
print("[每次走 5,000 步，重跑 40 次]\n" + txt.table(rows, ["步長", "搬家的比例", "40 次的平均落在", "平均差多少（百分點）", "抵得上幾個獨立樣本"]))
print("[格點撐不住] 每個未知數切 100 格")
for d, what in ((1, "一家店"), (3, "平均、散布、一家店"), (42, "四十區的層級模型")):
    print(f"  {d:>2} 個未知數（{what}）：10^{2 * d} 格")
