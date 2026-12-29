"""Ch 26 共用：格點上的後驗，和幾個固定數字。"""
import sys
from pathlib import Path

import numpy as np
from scipy import stats

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from stlab import est, sim, txt, world  # noqa: E402,F401

A, B = 4, 26                       # 先驗：30 張想像的舊單，4 張遲到
EST, SE, LINE = 1.57, 0.373, 0.9   # 一頁結帳：估計、標準誤、打平點（百分點）
P = (np.arange(20_000) + 0.5) / 20_000  # 遲到率的候選值，兩萬格


def posterior(grid, prior, like):
    """格點法：先驗 × 概似，再除以總和。整個貝氏估計就是這兩行。"""
    w = prior * like
    return w / w.sum()


def summary(grid, w, level=0.95):
    """一堆候選值和它們的權重 → (平均, 下界, 上界)。"""
    c = np.cumsum(w)
    return float(grid @ w), *(float(grid[np.searchsorted(c, q)]) for q in (0.5 - level / 2, 0.5 + level / 2))
