"""要跑幾次 A/A，才看得出誤報率不對？"""
import numpy as np
from xp import est, txt

binom = est.stats.binom


def caught(n, true, line=0.001):
    """誤報率真的是 true 時，n 次 A/A 的雙尾二項檢定（門檻 line）有多少機會變紅。"""
    k = np.arange(n + 1)
    pm = binom.pmf(k, n, 0.05)
    order = np.argsort(pm, kind="stable")
    p = np.empty(n + 1)
    p[order] = np.cumsum(pm[order])
    return binom.pmf(k[p < line], n, true).sum()


Ns = (100, 500, 2_000, 10_000)
print("[誤報率的檢查會變紅的機會] 門檻 0.001")
print(txt.table([[f"{100 * t:.0f}%"] + [f"{100 * caught(n, t):.1f}%" if t == .05 else f"{100 * caught(n, t):.0f}%" for n in Ns] for t in (.05, .06, .07, .10, .15, .20, .03, .02)],
                ["真正的誤報率"] + [f"{n:,} 次" for n in Ns]))
lo, hi = binom.ppf([.0005, .9995], 500, .05) / 500
print(f"  500 次時，{100 * lo:.1f}%～{100 * hi:.1f}% 之間都還算正常")
