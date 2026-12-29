"""Ch 20 共用。solve() 是課文推導出來的最小平方法，leftover() 是「扣掉 Z 說得出來的部分」。"""
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from stlab import est, sim, txt, world  # noqa: E402,F401

SEEN = ["orders_pre", "tenure", "dist", "office"]  # 辦卡之前就知道的欄位，和 Ch 1 相同


def with_const(*cols):
    return np.column_stack([np.ones(len(cols[0])), *cols])


def solve(y, X):
    """讓殘差和每一欄都垂直：XᵀX b ＝ Xᵀy。"""
    return np.linalg.solve(X.T @ X, X.T @ y)


def leftover(v, Z):
    """v 裡面，Z 的直線組合說不出來的部分（殘差）。"""
    return v - Z @ solve(v, Z)


def r2(y, resid):
    return 1 - np.var(resid) / np.var(y)
