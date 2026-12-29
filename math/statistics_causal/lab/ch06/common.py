"""本章共用：把對照組兩萬人的消費當母體、區間的命中與漏接、一行高的小分布圖。"""
import sys
from pathlib import Path

import numpy as np
from scipy import stats

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from stlab import est, sim, txt, world  # noqa: E402,F401


def spend():
    """一頁結帳實驗的對照組：每人兩週消費（NT$）。"""
    df, _ = world.checkout_ab()
    return df.spend[df.arm == 0].to_numpy(float)


def misses(make, mu, n, reps, seed=0):
    """每次抽 n 個算 95% t 區間。回傳 (整段在真值左邊的比例, 整段在右邊的比例, 每次的平均)。"""
    q = stats.t.ppf(0.975, n - 1)

    def one(x):
        m, h = x.mean(axis=1), q * x.std(axis=1, ddof=1) / np.sqrt(n)
        return np.array([m + h < mu, m - h > mu, m])
    low, high, m = sim.draws(make, one, reps, n, seed)
    return low.mean(), high.mean(), m


def spark(v):
    v = np.asarray(v, float)
    return "".join(" ▁▂▃▄▅▆▇█"[int(np.ceil(8 * x / v.max() - 1e-9))] for x in v)
