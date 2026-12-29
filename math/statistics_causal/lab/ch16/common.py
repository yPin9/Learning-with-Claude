"""Ch 16 共用。"""
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from stlab import est, sim, txt, world  # noqa: E402,F401


def heads(arm):
    return np.bincount(np.asarray(arm), minlength=2)


def lift(df, w=None):
    """結帳成功率差（百分點）。w 是每個人的權重。"""
    w, rate = np.ones(len(df)) if w is None else w, []
    for a in (0, 1):
        m = (df.arm == a).to_numpy()
        rate.append((w[m] @ df.orders[m]) / (w[m] @ df.sessions[m]))
    return 100 * (rate[1] - rate[0])
