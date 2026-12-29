"""Ch 30 共用：傾向分數（沿用 Ch 22 的辦卡模型）、權重、幾種估計法。"""
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from stlab import est, sim, txt, world  # noqa: E402,F401

SEEN = ["orders_pre", "tenure", "dist", "office"]
NAMES = {"orders_pre": "前期單數", "tenure": "註冊幾個月", "dist": "離商圈幾公里", "office": "地址是辦公室"}


def with_const(*cols):
    return np.column_stack([np.ones(len(cols[0])), *cols])


def back(df):
    """配對與模型用的四欄背景；前期單數取對數（Ch 22 第六節）。"""
    return np.column_stack([np.log1p(df.orders_pre), df.dist, df.tenure, df.office]).astype(float)


def score(df):
    """傾向分數 e(X)：背景長這樣的人，有幾成會辦卡。"""
    X = with_const(*back(df).T)
    return 1 / (1 + np.exp(-X @ est.logit(df.card, X).b))


def outcome(df, d):
    """只用 card＝d 的人學一條直線，替每個人猜單數。前期單數直接放，不取對數。"""
    X = with_const(*[df[c] for c in SEEN]).astype(float)
    m = (df.card == d).to_numpy()
    return X @ est.ols(df.orders[m], X[m]).b


def att_weights(t, e):
    return np.where(t == 1, 1.0, e / (1 - e))


def strata(y, t, e, bins=20):
    """照持卡人的傾向分數切成 bins 層，層內相減，再用持卡人的人數加權。"""
    cut = np.quantile(e[t == 1], np.linspace(0, 1, bins + 1)[1:-1])
    s = np.searchsorted(cut, e)
    n1, n0 = np.bincount(s, t), np.bincount(s, 1 - t)
    gap = np.bincount(s, y * t) / n1 - np.bincount(s, y * (1 - t)) / n0
    return float(gap @ n1 / n1.sum())
