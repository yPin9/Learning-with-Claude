"""同一套方法做一百次，看區間套中幾次。"""
import numpy as np
from scipy import stats

from common import est, sim, spend, txt, upright

y, n = spend(), 400
mu, q = y.mean(), stats.t.ppf(0.975, n - 1)
make = lambda g, s: y[g.integers(0, len(y), s)]  # noqa: E731


def interval(x):
    m, h = x.mean(axis=1), q * x.std(axis=1, ddof=1) / np.sqrt(n)
    return np.array([m - h, m + h, m])


lo, hi, _ = sim.draws(make, interval, 100, n, seed=7)
miss = (lo > mu) | (hi < mu)
print(f"[一百次] 每次隨機抽 {n} 人，算平均消費的 95% 區間；橫線是真值 {mu:.0f}，╳ 是沒套中的")
print(upright(lo, hi, mu))
print(f"  套中 {100 - miss.sum()} 次，沒套中 {miss.sum()} 次；區間寬度從 {(hi - lo).min():.0f} 到 {(hi - lo).max():.0f} 元")
R = 40_000
lo, hi, m = sim.draws(make, interval, R, n, seed=8)
p, se = sim.rate((lo <= mu) & (mu <= hi))
print(f"[長期] 做 {R:,} 次，套中 {100 * p:.1f}%（模擬誤差 ±{196 * se:.1f}）")
again = sim.draws(make, lambda x: x.mean(axis=1), R, n, seed=9)
print(f"[重做一次] 新的平均落在上一次區間裡的比例：{100 * ((lo <= again) & (again <= hi)).mean():.1f}%")
inside = ((y >= lo[0]) & (y <= hi[0])).mean()
print(f"[讀成人的範圍] 第一個區間 {lo[0]:.0f}～{hi[0]:.0f} 元，兩週消費落在裡面的使用者只有 {100 * inside:.0f}%")
