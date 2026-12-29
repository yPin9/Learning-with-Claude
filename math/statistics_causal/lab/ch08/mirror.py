"""自助法猜的晃動，和真的重抽母體的晃動，差多少。加 --wrong 會忘記放回去。"""
import sys

import numpy as np
from scipy import stats

from common import boot, est, sim, spend, txt

WRONG = "--wrong" in sys.argv
y, n, g = spend(), 400, sim.rng(21)
x = y[g.integers(0, len(y), n)]
F = {"平均": np.mean, "中位數": np.median, "P90": lambda v, axis=None: np.quantile(v, 0.9, axis=axis),
     "P90 ÷ 中位數": lambda v, axis=None: np.quantile(v, 0.9, axis=axis) / np.median(v, axis=axis)}
rows, bad = [], 0
for k, f in F.items():
    real = sim.draws(lambda g, s: y[g.integers(0, len(y), s)], lambda a: f(a, axis=1), 10_000, n, seed=1)  # 真的抽一萬次母體
    if WRONG:
        d = np.array([f(g.permutation(x)) for _ in range(2_000)])
    else:
        d = boot(x, f, 2_000, g)
    ok = 0.6 < d.std() / real.std() < 1.6
    bad += not ok
    fmt = "{:.2f}" if "÷" in k else "{:.0f}"
    sf = "{:.2f}" if "÷" in k else "{:.1f}"
    lo, hi = np.quantile(d, [0.025, 0.975])
    rows.append([k, fmt.format(f(y)), fmt.format(f(x)), sf.format(real.std()), sf.format(d.std()), f"{fmt.format(lo)}～{fmt.format(hi)}", "ok" if ok else "不符"])
print(f"母體 {len(y):,} 人；手上只有一份 {n} 人的樣本，重抽 2,000 次")
print(txt.table(rows, ["", "真值", "這份樣本", "真正的晃動", "自助法猜的", "百分位區間", ""]))
if not WRONG:
    lo, hi, _ = est.boot(x, np.median, reps=20_000, seed=3)
    r = stats.bootstrap((x,), np.median, n_resamples=20_000, method="percentile", rng=np.random.default_rng(4), batch=2_000).confidence_interval
    d = boot(x, np.median, 20_000, g)
    a, b = np.quantile(d, [0.025, 0.975])
    print(f"[對答案] 中位數的 95% 區間：自己寫 {a:.0f}～{b:.0f}、est.boot {lo:.0f}～{hi:.0f}、scipy {r.low:.0f}～{r.high:.0f}")
sys.exit(bad > 0)
