"""小樣本常用的統計。原理在 math/statistics_causal；這裡只負責算對。"""
import math

import numpy as np


def median(xs):
    return pct(xs, 50)


def pct(xs, q):
    xs = list(xs)
    if not xs:
        raise ValueError("沒有資料，不能算百分位數")
    return float(np.percentile(xs, q))


def wilson(k, n, z=1.96):
    """比例的 Wilson 區間。n 很小時比 p ± 1.96·SE 可靠。"""
    if n == 0:
        raise ValueError("n = 0")
    p, z2 = k / n, z * z
    mid = (p + z2 / (2 * n)) / (1 + z2 / n)
    half = z / (1 + z2 / n) * math.sqrt(p * (1 - p) / n + z2 / (4 * n * n))
    return mid - half, mid + half


def bootstrap(xs, stat=np.median, n=4000, seed=7, level=95):
    """重抽樣區間：把手上的資料放回抽樣 n 次，看統計量會晃多少。"""
    xs = np.asarray(list(xs), dtype=float)
    if xs.size < 2:
        raise ValueError("至少要兩筆資料")
    r = np.random.default_rng(seed)
    vals = [stat(r.choice(xs, xs.size)) for _ in range(n)]
    a = (100 - level) / 2
    return float(np.percentile(vals, a)), float(np.percentile(vals, 100 - a))


def brier(ps, ys):
    """Brier 分數：預測機率與結果（0/1）的平均平方差。0 最好；永遠說 50% 會得到 0.25。"""
    ps, ys = np.asarray(ps, float), np.asarray(ys, float)
    if ps.size == 0 or ps.size != ys.size:
        raise ValueError("預測與結果的數量要相同，而且不能是零")
    return float(np.mean((ps - ys) ** 2))
