"""三種校正，從最小的 p 開始一步一步做；和 est 對答案。加 --wrong 會把 BH 的「找最後一個」寫成「遇到第一個失敗就停」。"""
import sys

import numpy as np

from common import est, sim, txt, world

WRONG = "--wrong" in sys.argv


def holm(p, a=0.05):
    keep = np.zeros(len(p), bool)
    for i, j in enumerate(np.argsort(p)):      # 由小到大
        if p[j] > a / (len(p) - i):            # 還剩幾個沒過，就除以幾
            break                              # 第一次失敗就停
        keep[j] = True
    return keep


def bh(p, q=0.05):
    o, m = np.argsort(p), len(p)
    ok = p[o] <= q * np.arange(1, m + 1) / m   # 第 i 名和 i × q / m 比
    if not ok.any():
        return np.zeros(m, bool)
    last = np.argmin(ok) - 1 if WRONG and not ok.all() else np.flatnonzero(ok)[-1]  # 最後一個在線下的名次
    keep = np.zeros(m, bool)
    keep[o[:last + 1]] = True                  # 它和它前面的全部算數
    return keep


df, truth = world.many_metrics()
p = df.p.to_numpy()
o, m = np.argsort(p), len(p)
h, b = holm(p), bh(p)
mark = lambda v: "✓" if v else "—"  # noqa: E731
print("[一個實驗、二十個指標] 依 p 值排序，前八名")
print(txt.table([[str(i + 1), df.metric[j], f"{p[j]:.5f}", mark(p[j] < 0.05), mark(p[j] <= 0.05 / m), f"{0.05 / (m - i):.5f}", mark(h[j]), f"{0.05 * (i + 1) / m:.4f}", mark(b[j])] for i, j in enumerate(o[:8])],
                ["名次", "指標", "p 值", "< 0.05", "Bonferroni", "Holm 門檻", "過", "BH 門檻", "過"]))
print(f"  打開答案，真的有變的是 {'、'.join(truth['real'])}")
ex = np.array([0.001, 0.008, 0.017, 0.018, 0.022, 0.20, 0.45, 0.60, 0.74, 0.92])
print("[換一組 p 值] " + "、".join(f"{v:g}" for v in ex))
print(f"  < 0.05：{(ex < 0.05).sum()} 個；Bonferroni：{(ex <= 0.005).sum()} 個；Holm：{holm(ex).sum()} 個；BH：{bh(ex).sum()} 個")
g, bad = sim.rng(3), 0
for _ in range(2_000):
    q = np.where(g.random(20) < 0.3, g.random(20) ** 6, g.random(20))
    bad += (holm(q) != (est.holm(q) <= 0.05)).any() or (bh(q) != (est.bh(q) <= 0.05)).any()
print(f"[對答案] 2,000 組隨機 p 值，和 est.holm、est.bh 不一致的：{bad} 組")
sys.exit(int(bad > 0))
