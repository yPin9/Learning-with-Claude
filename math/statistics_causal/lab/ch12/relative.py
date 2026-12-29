"""「提升了百分之幾」：分母也是估計值。"""
import numpy as np

from common import Z, est, sim, txt, world

df, _ = world.checkout_ab()
(r0, s0), (r1, s1) = (est.ratio(df.orders[df.arm == i], df.sessions[df.arm == i]) for i in (0, 1))


def both(r0, s0, r1, s1):
    """回傳兩種相對提升的標準誤：把舊版當成已知、兩邊都會晃。"""
    R = r1 / r0
    return R - 1, np.sqrt(s1 ** 2 + s0 ** 2) / r0, np.sqrt(s1 ** 2 + R ** 2 * s0 ** 2) / r0


rel, a, b = both(r0, s0, r1, s1)
print(f"[一頁結帳] {100 * r0:.1f}% → {100 * r1:.1f}%：{100 * (r1 - r0):+.2f} 個百分點，相對 {100 * rel:+.1f}%")
print(f"  直接除以舊版 {100 * (rel - Z * a):+.2f}%～{100 * (rel + Z * a):+.2f}%；兩邊都會晃 {100 * (rel - Z * b):+.2f}%～{100 * (rel + Z * b):+.2f}%")
g, R, n, rows = sim.rng(4), 200_000, 5_000, []
for p, lift in ((0.02, 1.0), (0.02, 1.5), (0.02, 3.0), (0.58, 1.03)):
    x, y = g.binomial(n, p, R) / n, g.binomial(n, p * lift, R) / n
    rel, a, b = both(x, np.sqrt(x * (1 - x) / n), y, np.sqrt(y * (1 - y) / n))
    log = b / (1 + rel)
    lo, hi = np.exp(np.log1p(rel) - Z * log) - 1, np.exp(np.log1p(rel) + Z * log) - 1
    d = lift - 1
    rows.append([f"{100 * p:.0f}%", f"{100 * d:+.0f}%"] + [f"{100 * v.mean():.1f}%" for v in (np.abs(rel - d) <= Z * a, np.abs(rel - d) <= Z * b, (lo <= d) & (d <= hi))])
print(f"[命中率] 每組 {n:,} 人，{R:,} 次，目標 95%")
print(txt.table(rows, ["舊版", "真正的相對提升", "直接除以舊版", "delta method", "取 log 再還原"]))
