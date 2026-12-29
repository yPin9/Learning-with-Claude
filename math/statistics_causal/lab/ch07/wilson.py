"""把「哪些 p 說得通」解出來。加 --wrong 會漏掉根號裡的 z²/4。"""
import sys

import numpy as np
from scipy import stats

from common import est, txt, wald

WRONG, Z = "--wrong" in sys.argv, stats.norm.ppf(0.975)


def mine(k, n):
    """(p̂−p)² ＝ z²·p(1−p)/n 的兩個根。"""
    a, b, c = n + Z * Z, -(2 * k + Z * Z), k * k / n
    if WRONG:
        mid, half = -b / (2 * a), Z / a * np.sqrt(k * (n - k) / n)  # 少了 z²/4
        return mid - half, mid + half
    d = np.sqrt(b * b - 4 * a * c)
    return (-b - d) / (2 * a), (-b + d) / (2 * a)


def scan(k, n):
    """不解方程式：把每個候選的 p 都試一次，留下說得通的。"""
    p = np.linspace(0, 1, 1_000_001)[1:-1]
    ok = p[np.abs(k / n - p) <= Z * np.sqrt(p * (1 - p) / n)]
    return ok[0], ok[-1]


pc = lambda t: f"{100 * t[0]:.2f}～{100 * t[1]:.2f}%"  # noqa: E731
rows, bad = [], 0
for k, n in ((1, 250), (4, 1_000), (0, 250), (8, 10), (600, 1_000)):
    m, s, e = mine(k, n), scan(k, n), est.wilson(k, n)
    ok = max(abs(m[0] - s[0]), abs(m[1] - s[1]), abs(m[0] - e[0]), abs(m[1] - e[1])) < 2e-6
    bad += not ok
    rows.append([f"{k} / {n:,}", pc(wald(k, n)), pc(m), pc(s), "ok" if ok else "不符"])
print(txt.table(rows, ["件數", "Wald", "解出來", "一個一個試", ""]))
if WRONG:
    sys.exit(bad > 0)


def cover(f, n, p):
    """精確命中率：把每一種可能的件數都算進去，不用模擬。"""
    k = np.arange(n + 1)
    lo, hi = f(k, n)
    return stats.binom.pmf(k, n, p)[(lo <= p) & (p <= hi)].sum()


print("[命中率] 名目都是 95%")
rows = [[f"{100 * p:g}%", f"{n:,}", f"{n * p:g}", f"{100 * cover(wald, n, p):.1f}%", f"{100 * cover(est.wilson, n, p):.1f}%"]
        for p, n in ((0.004, 250), (0.004, 1_000), (0.004, 5_000), (0.05, 20), (0.05, 100), (0.5, 20), (0.5, 100))]
print(txt.table(rows, ["真正的比例", "n", "預期件數", "Wald", "Wilson"]))
