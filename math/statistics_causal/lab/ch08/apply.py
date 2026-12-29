"""一頁結帳：平均、中位數、P90 的差，各組自己重抽。"""
import numpy as np

from common import est, sim, txt, world

df, _ = world.checkout_ab()
a, b = (df.spend[df.arm == k].to_numpy(np.float32) for k in (0, 1))
F = {"平均": np.mean, "中位數": np.median, "P90": lambda v, axis: np.quantile(v, 0.9, axis=axis), "P99": lambda v, axis: np.quantile(v, 0.99, axis=axis)}
g, B = sim.rng(81), 1_000
diff = {k: [] for k in F}
for _ in range(B // 100):
    x, y = (v[g.integers(0, len(v), (100, len(v)))] for v in (a, b))
    for k, f in F.items():
        diff[k].append(f(y, axis=1) - f(x, axis=1))
rows = []
for k, f in F.items():
    d = np.concatenate(diff[k])
    lo, hi = np.quantile(d, [0.025, 0.975])
    rows.append([k, f"{f(a, axis=0):,.0f}", f"{f(b, axis=0) - f(a, axis=0):+.1f}", f"{lo:+.1f}～{hi:+.1f}"])
e = est.diff(a, b)
print(txt.table(rows, ["每人兩週消費", "舊版", "新版 − 舊版", "自助法 95% 區間"]))
print(f"  平均那一列有公式可以對：{e.lo:+.1f}～{e.hi:+.1f}")
