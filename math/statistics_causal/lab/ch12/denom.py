"""分母被改動碰到的時候：成功率往一邊，訂單往另一邊。"""
import numpy as np

from common import est, sim, txt, world

g, N = sim.rng(3), 40_000
df, truth = world.checkout_ab()
S, P = df.sessions.to_numpy(), truth.hidden.p0.to_numpy()
arm = g.integers(0, 2, N) == 1


def report(title, s, k):
    rows = []
    for name, e, base, unit in (("結帳次數／人", est.diff(s[~arm], s[arm]), s[~arm].mean(), 1), ("成功率（百分點）", est.diff_ratio(k[~arm], s[~arm], k[arm], s[arm]), k[~arm].sum() / s[~arm].sum(), 100), ("完成單數／人", est.diff(k[~arm], k[arm]), k[~arm].mean(), 1)):
        rows.append([name, f"{unit * base:.2f}", f"{unit * e.est:+.3f}", f"{unit * e.lo:+.3f}～{unit * e.hi:+.3f}"])
    print(title)
    print(txt.table(rows, ["", "舊版", "新版 − 舊版", "95% 區間"]))


base = g.binomial(S, P)
extra = g.poisson(0.20 * S)                              # 大按鈕多帶進來的，兩成五會成功
report("[甲：放大「去結帳」按鈕] 原本的結帳完全不受影響，另外多出一些隨手點進來的", S + arm * extra, base + arm * g.binomial(extra, 0.25))
gone = g.binomial(S, 0.10)                               # 被確認頁勸退的，原本有四成會成功
lost = np.minimum(g.binomial(gone, 0.40), base)
keep = np.maximum(S - arm * gone, 0)
report("[乙：結帳前多一頁確認] 一成的結帳被勸退，其餘完全不受影響", keep, np.minimum(base - arm * lost, keep))
