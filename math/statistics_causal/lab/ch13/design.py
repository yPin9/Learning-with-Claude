"""同樣的人、同樣的人數，換抽籤方式。"""
import numpy as np
from common import blocked, complete, diff, neyman, roster, sim, strata, txt

R = 12_000
df, y0, y1 = roster()
n, tau, pre = len(y0), (y1 - y0).mean(), df.orders_pre.to_numpy(float)
region = df.region.to_numpy()


def coin(g, r, n):
    return (g.random((r, n)) < 0.5).astype(float)


def rerandom(limit=0.02):
    """兩組的前期單數差超過 limit 個標準差就重抽，直到通過。"""
    def assign(g, r, n):
        kept = []
        while sum(map(len, kept)) < r:
            z = complete(g, min(r, 500), n)
            kept.append(z[np.abs(diff(z, pre, pre)) < limit * pre.std()])
        return np.concatenate(kept)[:r]
    return assign


def by_region(g, r, n):
    return complete(g, r, 40)[:, region]


rows = []
for name, f in [("每人各擲一次銅板", coin), ("完全隨機（剛好一半）", complete), ("分層：依地址是否辦公室", strata(df.office.to_numpy())),
                ("區組：依前期單數，四人一組", blocked(pre, 4)), ("配對：依前期單數，兩人一組", blocked(pre, 2)),
                ("重新隨機化：前期差 < 0.02 sd", rerandom()), ("整個營運區一起抽", by_region)]:
    got, se = sim.draws(lambda g, s: f(g, *s), lambda z: np.array([diff(z, y0, y1), neyman(z, y0, y1)]), R, n, seed=3)
    rows.append([name, got.mean(), got.std(ddof=1), np.sqrt((se ** 2).mean()), np.mean(np.abs(got - tau) < 1.96 * se)])
v = rows[1][2] ** 2
print(f"[抽籤方式] {n:,} 人、每種 {R:,} 次，真值 {tau:.3f}")
print(txt.table([[a, f"{b:.3f}", f"{c:.3f}", f"{100 * (c * c / v - 1):+.0f}%", f"{d:.3f}", f"{100 * e:.1f}%"] for a, b, c, d, e in rows],
                ["方式", "平均", "晃動", "變異", "Neyman 標準誤", "命中"]))


def within(key, size):
    """區組該用的標準誤：每組內各自算變異，再合起來。兩人一組時組內算不出變異，改用各對差距的離散。"""
    order = np.argsort(key, kind="stable")

    def se(z):
        r, y = len(z), np.where(z == 1, y1, y0)[:, order].reshape(len(z), -1, size)
        t = z[:, order].reshape(r, -1, size)
        m1, m0 = (y * t).sum(2) / (size / 2), (y * (1 - t)).sum(2) / (size / 2)
        if size == 2:
            return (m1 - m0).std(axis=1, ddof=1) / np.sqrt(n / 2)
        ss = ((y - m1[:, :, None]) ** 2 * t + (y - m0[:, :, None]) ** 2 * (1 - t)).sum(2) / (size / 2 - 1) / (size / 2)
        return np.sqrt(ss.sum(1)) * size / n
    return se


rows = []
for name, size in [("四人一組", 4), ("兩人一組", 2)]:
    f = within(pre, size)
    got, se = sim.draws(lambda g, s: blocked(pre, size)(g, *s), lambda z: np.array([diff(z, y0, y1), f(z)]), R, n, seed=3)
    rows.append([name, f"{got.std(ddof=1):.3f}", f"{np.sqrt((se ** 2).mean()):.3f}", f"{100 * np.mean(np.abs(got - tau) < 1.96 * se):.1f}%"])
print("[把區組算進標準誤]")
print(txt.table(rows, ["方式", "晃動", "組內標準誤", "命中"]))
