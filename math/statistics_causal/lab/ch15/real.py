"""不靠常態近似：直接拿工廠的 A/A 資料跑，順便看樣本太小時信賴序列守不守得住。"""
import numpy as np
from common import est, sim, txt, world


def one(g):
    df, _ = world.checkout_ab(n=4_000, effect=0, seed=int(g.integers(1 << 40)))
    o, v, cell = df.orders.to_numpy(float), df.sessions.to_numpy(float), (df.day + 14 * df.arm).to_numpy()
    n, so, sv, oo, ov, vv = (np.bincount(cell, w, 28).reshape(2, 14).cumsum(1) for w in (None, o, v, o * o, o * v, v * v))  # 逐日累積
    r = so / sv
    se = np.sqrt(((oo - 2 * r * ov + r * r * vv) * n / (n - 1) / sv ** 2).sum(0))  # 和 est.diff_ratio 同一條公式，用累積總和算
    gap = r[1] - r[0]
    lo, hi = est.always_valid(gap, se, .05)
    return np.r_[np.abs(gap / se) > 1.96, (lo > 0) | (hi < 0)]


h = sim.repeat(one, 1000, seed=156).astype(bool)
f = lambda v: "{:.1f}%（±{:.1f}）".format(*(100 * np.array(sim.rate(v)) * [1, 2]))  # noqa: E731
print("[工廠的 A/A] 四千人、14 天、一千次")
print(f"  只看最後一天 {f(h[:, 13])}；每天看用 1.96 {f(h[:, :14].any(1))}；每天看用信賴序列 {f(h[:, 14:].any(1))}")

g, rows = np.random.default_rng(157), []
for start in (5, 20, 100, 500):
    n = np.unique(np.logspace(np.log10(start), np.log10(2000), 60).astype(int))
    miss = []
    for r in sim.chunks(6000, 4000):
        x = np.where(g.random((r, 2000)) < .23, 0, g.lognormal(5.6, 1.0, (r, 2000)))  # 長尾消費
        mu = .77 * np.exp(5.6 + .5)
        s1, s2 = x.cumsum(1)[:, n - 1], (x ** 2).cumsum(1)[:, n - 1]
        m = s1 / n
        se = np.sqrt(np.maximum((s2 / n - m ** 2) * n / (n - 1), 1e-9) / n)
        lo, hi = est.always_valid(m, se, 40)
        miss.append(((lo > mu) | (hi < mu)).any(1))
    p, e = sim.rate(np.concatenate(miss))
    rows.append([f"{start}", f"{100 * p:.1f}%", f"±{200 * e:.1f}"])
print("[從第幾個人開始看] 長尾消費的平均，看到 2,000 人，曾經排除真值的比例（6,000 次）")
print(txt.table(rows, ["開始看", "漏掉", "模擬誤差"]))
