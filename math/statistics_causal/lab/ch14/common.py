"""Ch 14 共用。mine() 是課文推導出來的十行版本。"""
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from stlab import est, sim, txt, world  # noqa: E402,F401


def mine(y, x, arm):
    """CUPED：扣掉前期資料能預測的部分，再照平常的方法比平均。"""
    y, x, arm = np.asarray(y, float), np.asarray(x, float), np.asarray(arm)
    theta = np.mean((y - y.mean()) * (x - x.mean())) / np.mean((x - x.mean()) ** 2)
    left = y - theta * (x - x.mean())  # 剩下的，是前期資料說不出來的部分
    a, b = left[arm == 0], left[arm == 1]
    gap, se = b.mean() - a.mean(), np.sqrt(a.var(ddof=1) / len(a) + b.var(ddof=1) / len(b))
    return gap, se, theta, 1 - left.var() / y.var()


def leftover(y, cols):
    """用多欄前期資料做線性預測後剩下的部分（加回平均）。"""
    y, X = np.asarray(y, float), np.column_stack([np.ones(len(y)), *cols])
    return y - X @ np.linalg.lstsq(X, y, rcond=None)[0] + y.mean()
