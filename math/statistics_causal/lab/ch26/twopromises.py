"""同樣寫 95%，保證的是兩件事。上半固定真值、重抽資料；下半固定資料、看真值。"""
import numpy as np

from common import A, B, est, sim, stats, txt

g, n, R = sim.rng(7), 3, 2_000_000
k = np.arange(n + 1)
W = np.array([est.wilson(i, n) for i in k])
C = np.array([stats.beta(A + i, B + n - i).ppf([0.025, 0.975]) for i in k])
print("[三單的店，兩種 95% 區間]")
print(txt.table([[f"3 中 {i}", f"{W[i, 0]:.0%}～{W[i, 1]:.0%}", f"{C[i, 0]:.0%}～{C[i, 1]:.0%}"] for i in k], ["資料", "信賴區間（Wilson）", "可信區間"]))
inside = lambda T, i, p: (T[i, 0] <= p) & (p <= T[i, 1])
rows = []
for p in (0.05, 0.13, 0.30, 0.50):
    i = g.binomial(n, p, R)
    rows.append([f"{p:.0%}", f"{inside(W, i, p).mean():.0%}", f"{inside(C, i, p).mean():.0%}"])
print("[固定一家店，一直重抽三單] 套中真值的比例\n" + txt.table(rows, ["真正遲到率", "信賴區間", "可信區間"]))
p = g.beta(A, B, R)
i = g.binomial(n, p)
rows = [[f"3 中 {j}", f"{(i == j).mean():.1%}", f"{inside(W, i, p)[i == j].mean():.1%}", f"{inside(C, i, p)[i == j].mean():.1%}"] for j in k]
rows.append(["全部的店", "100%", f"{inside(W, i, p).mean():.1%}", f"{inside(C, i, p).mean():.1%}"])
print("[兩百萬家店各送三單，按看到的資料分堆] 套中真值的比例\n" + txt.table(rows, ["看到什麼", "占幾成", "信賴區間", "可信區間"]))
