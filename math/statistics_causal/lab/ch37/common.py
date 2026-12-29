"""Ch 37 共用：圖乙的資料、偏 R²、把偏 R² 換成偏誤。"""
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from stlab import est, sim, txt, world  # noqa: E402,F401

SEEN = ["orders_pre", "tenure", "dist", "office"]
EVEN = 1.27  # 現有持卡人的打平點（Ch 1）


def with_const(*cols):
    return np.column_stack([np.ones(len(cols[0])), *cols]).astype(float)


def rest(y, X):
    """y 裡面 X 解釋不掉的部分。"""
    return y - X @ np.linalg.lstsq(X, y, rcond=None)[0]


def pr2(a, b, X):
    """偏 R²：先扣掉 X，a 剩下的變異裡 b 能解釋幾成。"""
    return float(np.corrcoef(rest(a, X), rest(b, X))[0, 1] ** 2)


def fit(df):
    """直線迴歸。穩健值的公式用的是傳統標準誤（iid），不是 HC1。回傳有卡的係數、標準誤、自由度。"""
    X = with_const(df.card, *[df[c] for c in SEEN])
    q = est.ols(df.orders, X, se="iid").at(1)
    return q.est, q.se, len(df) - X.shape[1]
