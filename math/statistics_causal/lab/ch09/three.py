"""同一份資料，z、t、排列三種算法。加 --wrong 會用標準差代替標準誤。"""
import sys

import numpy as np
from scipy import stats

from common import est, sim, two_sided, txt, world

WRONG = "--wrong" in sys.argv
df, _ = world.checkout_ab()
g = sim.rng(2)
rows, bad = [], 0
for name, col, n in (("每人單數，40,000 人", "orders", None), ("每人單數，4,000 人", "orders", 4_000), ("每人消費，4,000 人", "spend", 4_000), ("每人消費，60 人", "spend", 60)):
    d = df if n is None else df.iloc[g.choice(len(df), n, replace=False)]
    a, b = (d[col][d.arm == k].to_numpy(float) for k in (0, 1))
    diff = b.mean() - a.mean()
    se = np.sqrt(a.var(ddof=1) / len(a) + b.var(ddof=1) / len(b))
    if WRONG:
        se = np.sqrt(a.var(ddof=1) + b.var(ddof=1))
    z = two_sided(diff / se)
    t = est.diff(a, b).p
    perm = est.permute(a, b, reps=2_000 if n is None else 5_000, seed=3)
    s = stats.ttest_ind(b, a, equal_var=False).pvalue
    ok = abs(z - perm) < 0.05 and abs(t - s) < 1e-9
    bad += not ok
    f = lambda p: f"{p:.4f}"  # noqa: E731
    rows.append([name, f"{diff:+.3f}", f(z), f(t), f(perm), f(s), "ok" if ok else "不符"])
print(txt.table(rows, ["", "差距", "z", "t", "排列", "scipy", ""]))
sys.exit(bad > 0)
