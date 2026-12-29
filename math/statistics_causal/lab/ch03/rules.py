"""每一條規則：左邊照表算、右邊抽四千萬人數出來。"""
import sys

import numpy as np

from common import ev, pairs, sim, txt

N = 40_000_000
g, S = sim.rng(4), np.zeros((3, 3))
for r in sim.chunks(N, 1, cells=4_000_000):
    x, y = pairs(g, r)
    S += np.bincount(3 * x + y, minlength=9).reshape(3, 3)  # 每一格抽到幾人；之後只用次數，不再看機率
S /= N
xs, ys = np.meshgrid(range(3), range(3), indexing="ij")


def m(f):
    return (S * f(xs, ys)).sum()


def v(f):
    return m(lambda x, y: f(x, y) ** 2) - m(f) ** 2


ex, ey = ev(lambda x, y: x), ev(lambda x, y: y)
vx, vy = ev(lambda x, y: (x - ex) ** 2), ev(lambda x, y: (y - ey) ** 2)
cov = ev(lambda x, y: (x - ex) * (y - ey))
use = 0.0 if "--wrong" in sys.argv else cov  # --wrong：忘記共變異數
rows = [("E[X]", ex, m(lambda x, y: x)),
        ("E[3X＋2] ＝ 3E[X]＋2", 3 * ex + 2, m(lambda x, y: 3 * x + 2)),
        ("E[X＋Y] ＝ E[X]＋E[Y]", ex + ey, m(lambda x, y: x + y)),
        ("Var(X) ＝ E[(X−μ)²]", vx, v(lambda x, y: x)),
        ("Var(X) ＝ E[X²]−E[X]²", ev(lambda x, y: x * x) - ex ** 2, v(lambda x, y: x)),
        ("Var(3X＋2) ＝ 9Var(X)", 9 * vx, v(lambda x, y: 3 * x + 2)),
        ("Cov(X,Y) ＝ E[XY]−E[X]E[Y]", ev(lambda x, y: x * y) - ex * ey, m(lambda x, y: x * y) - m(lambda x, y: x) * m(lambda x, y: y)),
        ("Var(X＋Y) ＝ Var(X)＋Var(Y)＋2Cov", vx + vy + 2 * use, v(lambda x, y: x + y)),
        ("Var(X−Y) ＝ Var(X)＋Var(Y)−2Cov", vx + vy - 2 * use, v(lambda x, y: x - y))]
ok = [abs(a - b) < 0.003 for _, a, b in rows]
print(txt.table([[k, f"{a:.3f}", f"{b:.3f}", "ok" if o else "不符"] for (k, a, b), o in zip(rows, ok)], ["規則", "照規則算", "四千萬人", ""]))
sys.exit(not all(ok))
