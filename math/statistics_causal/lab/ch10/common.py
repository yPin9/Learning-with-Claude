"""本章共用：一頁結帳的每人單數，兩個世界各一條精確的分布；用它模擬整個實驗，不必真的造人。"""
import sys
from pathlib import Path

import numpy as np
from scipy import stats

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from stlab import est, sim, txt, world  # noqa: E402,F401

Z = stats.norm.ppf(0.975)


def orders_pmf():
    """回傳 (單數 0..K, 舊版的機率, 新版的機率)。用打開的答案算，不是估的。"""
    df, truth = world.checkout_ab()
    s, k = df.sessions.to_numpy(), np.arange(df.sessions.max() + 1)
    h = truth.hidden
    return k, *(stats.binom.pmf(k, s[:, None], h[c].to_numpy()[:, None]).mean(axis=0) for c in ("p0", "p1"))


def experiments(k, pa, pb, n, reps, g):
    """做 reps 次實驗，每組 n 人。回傳 (估計的差, 標準誤)。單數只有十幾種，抽「幾單的有幾人」就夠了。"""
    out = []
    for p in (pa, pb):
        c = g.multinomial(n, p / p.sum(), reps)
        m = c @ k / n
        out.append((m, (c @ k ** 2 / n - m ** 2) * n / (n - 1)))
    (a, va), (b, vb) = out
    return b - a, np.sqrt((va + vb) / n)
