"""Ch 18 共用。"""
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from stlab import est, sim, txt, world  # noqa: E402,F401


def lift(d):
    """一群人的結帳成功率差，單位是百分點。"""
    a, b = d[d.arm == 0], d[d.arm == 1]
    e = est.diff_ratio(a.orders, a.sessions, b.orders, b.sessions)
    return est.wrap(100 * e.est, 100 * e.se)


def gap(a, b):
    """兩個互不重疊的群，效果差多少（b − a）。變異相加。"""
    return est.wrap(b.est - a.est, np.hypot(a.se, b.se))


def shrink(e, se):
    """往整體平均收：群間真正的變異占多少，就保留多少。回傳 (收縮後, 保留比例, 群間標準差)。"""
    e, v = np.asarray(e, float), np.asarray(se, float) ** 2
    mid = np.average(e, weights=1 / v)
    between = max(0.0, e.var(ddof=1) - v.mean())  # 看到的離散 ＝ 真的離散 ＋ 抽樣雜訊
    keep = between / (between + v)
    return mid + keep * (e - mid), keep, np.sqrt(between)
