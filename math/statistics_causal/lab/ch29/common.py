"""Ch 29 共用：Ch 1 那份乾淨版的資料（辦不辦卡只看得到的欄位決定），以及固定的四欄背景。"""
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from stlab import dag, est, sim, txt, world  # noqa: E402,F401

SEEN = ["orders_pre", "tenure", "dist", "office"]


def with_const(*cols):
    return np.column_stack([np.ones(len(cols[0])), *cols])


def effect(df, extra=(), rows=None):
    """有卡的係數：控制四欄背景，再加 extra。rows 是只看哪些列。"""
    d = df if rows is None else df[rows]
    return est.ols(d.orders, with_const(d.card, *[d[c] for c in [*SEEN, *extra]]))
