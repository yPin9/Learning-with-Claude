"""一人一列、只有 0 和 1 的時候：幾種公式其實是同一條；件數少的時候才分得出高下。"""
import numpy as np
from scipy import stats

from common import Z, est, txt, world

df, _ = world.checkout_ab()
a, b = ((df.orders[df.arm == i] > 0).to_numpy(float) for i in (0, 1))
print("[兩週內至少成功一次的人] 百分點")
rows = []
for name, e in (("比例的公式＋Newcombe 區間", est.diff_prop(a.sum(), len(a), b.sum(), len(b))), ("當成 0／1 的平均，t 區間", est.diff(a, b)), ("當成比值，分母都是 1", est.diff_ratio(a, np.ones(len(a)), b, np.ones(len(b))))):
    rows.append([name, f"{100 * e.est:+.3f}", f"{100 * e.se:.4f}", f"{100 * e.lo:+.3f}～{100 * e.hi:+.3f}"])
print(txt.table(rows, ["", "差距", "標準誤", "95% 區間"]))
print("[件數少的時候] 95% 區間真正的命中率（把每一種結果都加起來，不是模擬）")
rows = []
for n, p, q in ((30, 0.02, 0.15), (100, 0.01, 0.04), (100, 0.10, 0.20), (2_000, 0.02, 0.03)):
    x = np.arange(n + 1)
    fx, fy = stats.binom.pmf(x, n, p), stats.binom.pmf(x, n, q)
    keep = (fx > 1e-9), (fy > 1e-9)
    X, Y = np.meshgrid(x[keep[0]], x[keep[1]], indexing="ij")
    w = np.outer(fx[keep[0]], fy[keep[1]])
    P, Q = X / n, Y / n
    half = Z * np.sqrt((P * (1 - P) + Q * (1 - Q)) / n)
    (l1, u1), (l2, u2) = est.wilson(X, n), est.wilson(Y, n)
    lo, hi = Q - P - np.hypot(Q - l2, u1 - P), Q - P + np.hypot(u2 - Q, P - l1)
    d = q - p
    ok = lambda lo, hi: 100 * w[(lo <= d + 1e-12) & (d <= hi + 1e-12)].sum()  # noqa: E731
    rows.append([f"{n:,}", f"{100 * p:.0f}% → {100 * q:.0f}%", f"{ok(Q - P - half, Q - P + half):.1f}%", f"{ok(lo, hi):.1f}%"])
print(txt.table(rows, ["每組幾人", "真正的比例", "估計 ± 1.96 標準誤", "Newcombe"]))
