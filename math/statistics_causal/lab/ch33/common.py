"""Ch 33 共用：點數送卡的資料、手寫的斷點估計、密度檢查，以及「精選徽章」的 S 形機制。"""
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from stlab import est, sim, txt, world  # noqa: E402,F401

CUT = 300


def edge(y, dist, w):
    """一側配一條加權直線，回傳它在門檻（dist＝0）的高度。"""
    dx = dist - np.average(dist, weights=w)
    slope = (w * dx * y).sum() / (w * dx * dx).sum()
    return np.average(y, weights=w) - slope * np.average(dist, weights=w)


def mine(y, x, cut, h):
    """斷點估計：右線的端點 − 左線的端點。越靠近門檻的人權重越大（三角核）。"""
    y, d = np.asarray(y, float), np.asarray(x, float) - cut
    right, left = (d >= 0) & (d < h), (d < 0) & (d > -h)
    return edge(y[right], d[right], 1 - d[right] / h) - edge(y[left], d[left], 1 + d[left] / h)


def poly(y, x, h, deg):
    """x 已經減掉門檻。兩側各配一條 deg 次曲線（三角核），回傳跳躍與標準誤。"""
    m = np.abs(x) < h
    u, over = x[m] / h, (x[m] >= 0).astype(float)
    X = np.column_stack([over, *[u ** k for k in range(deg + 1)], *[over * u ** k for k in range(1, deg + 1)]])
    f = est.ols(y[m], X, w=1 - np.abs(u))
    return f.b[0], f.se[0]


def density(x, cut=CUT, h=60, width=5):
    """每 width 一格數人頭，兩側各配一條直線，比門檻上的高度。人數的變異用卜瓦松（變異＝平均）。
    回傳 (左邊高度, 右邊高度, 差幾個標準誤)。"""
    d = np.arange(width / 2, h, width)  # 每一格中心離門檻多遠
    x = np.asarray(x, float) - cut
    count = lambda v: np.histogram(v, np.arange(0, h + width / 2, width))[0]
    right, left = count(x[x >= 0]), count(-x[x < 0])
    w = 1 - d / h
    dx = d - np.average(d, weights=w)
    a = w / w.sum() - np.average(d, weights=w) * w * dx / (w * dx * dx).sum()  # 端點高度 ＝ Σ a × 人數
    return a @ left, a @ right, (a @ right - a @ left) / np.sqrt(a ** 2 @ (left + right))


def badge(g, n=4_200, effect=0.0):
    """精選徽章：店家分數滿 80 就掛徽章。單數對分數是 S 形，徽章本身有沒有用由 effect 決定。"""
    s = g.normal(80, 8, n)
    base = 20 + 60 / (1 + np.exp(-(s - 80) / 5))
    return s - 80, g.poisson(np.clip(base + effect * (s >= 80) + g.normal(0, 12, n), 0, None))
