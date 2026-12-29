"""模擬迴圈。原則：一次產生 (reps, n) 的矩陣，讓 numpy 做迴圈；太大就分塊。"""
import numpy as np


def rng(seed):
    return np.random.default_rng(seed)


def chunks(reps, n, cells=8_000_000):
    """把 reps 次切成數塊，每塊最多 cells 個數字（約 64 MB）。"""
    step = max(1, cells // max(n, 1))
    while reps > 0:
        yield min(step, reps)
        reps -= step


def draws(make, stat, reps, n, seed=0):
    """make(rng, (r, n)) 產生資料，stat(矩陣) 對每一列算統計量；回傳長度 reps 的陣列。
    stat 也可以回傳 (k, r) 的陣列，結果就是 (k, reps)。"""
    g = rng(seed)
    return np.concatenate([np.atleast_1d(stat(make(g, (r, n)))) for r in chunks(reps, n)], axis=-1)


def repeat(fn, reps, seed=0):
    """無法向量化時用：fn(rng) 回傳一列數字；回傳 (reps, k)。每次用獨立的子種子。"""
    return np.array([fn(np.random.default_rng(s)) for s in np.random.SeedSequence(seed).spawn(reps)], float)


def rate(hits):
    """比例和它的模擬誤差（標準誤）。"""
    hits = np.asarray(hits, bool)
    p = hits.mean()
    return p, np.sqrt(p * (1 - p) / hits.size)


def score(est, truth, lo=None, hi=None):
    """一個估計方法的成績單：偏誤、標準差、RMSE；有區間就加命中率與平均寬度。"""
    est = np.asarray(est, float)
    out = dict(mean=est.mean(), bias=est.mean() - truth, sd=est.std(ddof=1), rmse=np.sqrt(np.mean((est - truth) ** 2)),
               mc_se=est.std(ddof=1) / np.sqrt(est.size))
    if lo is not None:
        lo, hi = np.asarray(lo, float), np.asarray(hi, float)
        out |= dict(cover=np.mean((lo <= truth) & (truth <= hi)), width=np.mean(hi - lo))
    return out
