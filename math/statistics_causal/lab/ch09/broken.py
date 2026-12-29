"""虛無假設不只一句話：把「沒有效果」留著，弄壞別的，p 值照樣會小。"""
import numpy as np

from common import est, sim, two_sided, txt, world

R, n = 2_000, 4_000
g = sim.rng(7)


def rate(f):
    return f"{100 * np.mean([f() < 0.05 for _ in range(R)]):.0f}%"


base = world.card_observational()[0]
lam = base.orders_pre.to_numpy(float)
s0, k0 = (world.checkout_ab()[0][c].to_numpy() for c in ("sessions", "orders"))


def clean():
    y, arm = lam[g.integers(0, len(lam), n)], g.integers(0, 2, n) == 1
    return est.diff(y[~arm], y[arm]).p


def lost():
    """新版當掉，買很少的人有一成五沒有留下紀錄。"""
    y, arm = lam[g.integers(0, len(lam), n)], g.integers(0, 2, n) == 1
    keep = ~(arm & (y == 0) & (g.random(n) < 0.15))
    return est.diff(y[keep & ~arm], y[keep & arm]).p


def rows_as_people():
    """把每次結帳當成一個獨立的人。"""
    i, arm = g.integers(0, len(s0), n), g.integers(0, 2, n) == 1
    s, k = s0[i], k0[i]
    a, b = (k[m].sum() / s[m].sum() for m in (~arm, arm))
    p = k.sum() / s.sum()
    return two_sided((b - a) / np.sqrt(p * (1 - p) * (1 / s[~arm].sum() + 1 / s[arm].sum())))


def peek():
    """每 1,000 人看一次，看到顯著就停，共四次。"""
    y, arm = lam[g.integers(0, len(lam), n)], g.integers(0, 2, n) == 1
    return min(est.diff(y[:m][~arm[:m]], y[:m][arm[:m]]).p for m in (1_000, 2_000, 3_000, 4_000))


print(f"新版完全沒有效果，每種情況 {R:,} 次、每次 {n:,} 人；p < 0.05 的比例應該是 5%")
print(txt.table([["一切正常", rate(clean)], ["新版有一成五的零單使用者沒留下紀錄", rate(lost)], ["把每次結帳當成一個人", rate(rows_as_people)], ["看四次，顯著就停", rate(peek)]], ["", "p < 0.05"]))
