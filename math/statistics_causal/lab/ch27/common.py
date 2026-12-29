"""Ch 27 共用：八百家店，和「行李該裝幾張」的算法。"""
import sys
from pathlib import Path

import numpy as np
from scipy import stats

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from stlab import est, sim, txt, world  # noqa: E402,F401


def load(seed=9):
    """回傳 (資料表, 每家真正的遲到率)。真值只有模擬才有。"""
    df, truth = world.shops(seed=seed)
    return df, truth.hidden.p.to_numpy()


def spread(k, n, forget=False):
    """從資料估 店與店的真差異 B，和行李的張數 s ＝ m(1−m)/B − 1。forget：忘了扣掉抽樣雜訊。"""
    x, m = k / n, k.sum() / n.sum()
    w = n / (n + 30)                                     # 單數多的店說話大聲一點，但不要獨占
    noise = 0 if forget else m * (1 - m) / n
    B = max((w * ((x - m) ** 2 - noise)).sum() / (w * (1 - (0 if forget else 1 / n))).sum(), 1e-6)
    return m, B, m * (1 - m) / B - 1


def rmse(a, b):
    return float(np.sqrt(np.mean((a - b) ** 2)))


def worst(v, size=10):
    """分數最高的 size 家。同分時照店號，結果才會固定。"""
    return np.argsort(-v, kind="stable")[:size]
