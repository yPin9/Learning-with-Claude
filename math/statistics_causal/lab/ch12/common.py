"""本章共用：一頁結帳的資料，和課文推導出來的四行版本。"""
import sys
from pathlib import Path

import numpy as np
from scipy import stats

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from stlab import est, sim, txt, world  # noqa: E402,F401

Z = stats.norm.ppf(0.975)


def mine(k, s):
    """整體比值與標準誤。k 是每人成功次數、s 是每人結帳次數，一人一個數字。"""
    r = k.sum() / s.sum()
    e = k - r * s                                    # 這個人比照平均成功率，多成功了幾次
    return r, e.std(ddof=1) / np.sqrt(len(k)) / s.mean()


def rows_se(k, s):
    """把每次結帳當成一個獨立的人（錯的）。"""
    r = k.sum() / s.sum()
    return r, np.sqrt(r * (1 - r) / s.sum())
