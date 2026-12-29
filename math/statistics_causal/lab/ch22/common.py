"""Ch 22 共用：機率與對數勝算互換，以及用邏輯迴歸算「每個人有收信／沒收信」的平均機率。"""
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from stlab import est, sim, txt, world  # noqa: E402,F401


def prob(eta):
    return 1 / (1 + np.exp(-eta))


def odds(p):
    return p / (1 - p)


def with_const(*cols):
    return np.column_stack([np.ones(len(cols[0])), *cols])


def both_ways(b, X, j=1, w=None):
    """把第 j 欄全部改成 0、再全部改成 1，各算一次平均機率。其他欄維持每個人自己的樣子。"""
    X0, X1 = X.copy(), X.copy()
    X0[:, j], X1[:, j] = 0, 1
    return np.average(prob(X0 @ b), weights=w), np.average(prob(X1 @ b), weights=w)


def card_model(df):
    """預測誰會辦卡，只用辦卡之前的欄位。"""
    return df.card.to_numpy(float), with_const(np.log1p(df.orders_pre), df.dist, df.tenure, df.office)
