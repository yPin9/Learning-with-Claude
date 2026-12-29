"""本章共用：對照組兩萬人的消費當母體、直接用定義寫的二項與卜瓦松、一行高的小分布圖。"""
import math
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from stlab import est, sim, txt, world  # noqa: E402,F401


def control():
    """一頁結帳實驗的對照組：一人一列，兩週的 orders 與 spend（NT$）。"""
    df, _ = world.checkout_ab()
    return df[df.arm == 0]


def spend():
    return control().spend.to_numpy(float)


def binom(k, n, p):
    """n 次裡剛好中 k 次：有幾種排法 × 每一種排法的機率。"""
    return math.comb(n, k) * p ** k * (1 - p) ** (n - k)


def poisson(k, lam):
    """平均 lam 件時，剛好發生 k 件。"""
    return math.exp(-lam) * lam ** k / math.factorial(k)


def skew(x):
    x = np.asarray(x, float)
    return float(np.mean((x - x.mean()) ** 3) / x.std() ** 3)


def spark(v):
    v = np.asarray(v, float)
    return "".join(" ▁▂▃▄▅▆▇█"[int(np.ceil(8 * x / v.max() - 1e-9))] for x in v)
