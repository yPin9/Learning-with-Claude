"""Ch 21 共用：Ch 20 推導過的四個小函式，加上「回流券」這份資料。"""
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from stlab import est, sim, txt, world  # noqa: E402,F401

SEEN = ["orders_pre", "tenure", "dist", "office"]


def with_const(*cols):
    return np.column_stack([np.ones(len(cols[0])), *cols])


def solve(y, X):
    return np.linalg.solve(X.T @ X, X.T @ y)


def leftover(v, Z):
    v = np.asarray(v, float)
    return v - Z @ solve(v, Z)


def r2(y, X):
    """Y 的變異，有幾成能用 X 的直線組合說出來。"""
    return 1 - np.var(leftover(y, X)) / np.var(np.asarray(y, float))


def coupon(n=20_000, seed=21):
    """回流券：系統優先寄給前四週點得少的人，每張券讓人平均多點 0.4 單。寄不寄只看 orders_pre。"""
    g = np.random.default_rng(seed)
    df, _, lam = world._people(g, n)
    pre = df.orders_pre.to_numpy()
    sent = (g.random(n) < np.clip(0.75 - 0.2 * pre, 0.05, 1)).astype(int)
    return pd.DataFrame(dict(orders_pre=pre, sent=sent, orders=g.poisson(lam) + g.poisson(0.4, n) * sent))
