"""本章共用：兩組相減的 z、一頁結帳的子樣本、把 p 值換成後驗的計數。"""
import sys
from pathlib import Path

import numpy as np
from scipy import stats

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from stlab import est, sim, txt, world  # noqa: E402,F401

Z = stats.norm.ppf(0.975)


def shift(power, alpha=0.05):
    """真正的效果要是幾個標準誤，才會有這麼高的檢定力（另一邊的機會極小，忽略）。"""
    return stats.norm.ppf(1 - alpha / 2) + stats.norm.ppf(power)


def two_sided(z):
    return 2 * stats.norm.sf(np.abs(z))


def ideas(base, power, alpha=0.05, n=1_000):
    """n 個點子的計數表：回傳 (有效且顯著, 有效沒顯著, 沒效卻顯著, 沒效沒顯著)。"""
    good, bad = n * base, n * (1 - base)
    return good * power, good * (1 - power), bad * alpha, bad * (1 - alpha)
