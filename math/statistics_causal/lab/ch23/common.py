"""Ch 23 共用：扣掉免運卡真正效果之後的 40 區 × 60 週，和「一群一個數字」的檢定。"""
import sys
from pathlib import Path

import numpy as np
from scipy import stats

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from stlab import est, sim, txt, world  # noqa: E402,F401


def quiet(seed=4):
    """每區每週的單數，把免運卡的效果扣乾淨，只剩平常的起伏。回傳 40 × 60 的表。"""
    df, truth = world.rollout(homogeneous=True, seed=seed)
    return (df.y - truth.hidden.effect).to_numpy().reshape(world.REGIONS, -1)


def flat(M):
    """每一列扣掉自己的平均、每一欄扣掉自己的平均（區與週的虛擬變數，Ch 20 第四節）。"""
    return M - M.mean(1, keepdims=True) - M.mean(0, keepdims=True) + M.mean()


def halves(g, r, k=40, on=20):
    """r 次抽籤，每次 k 群抽 on 群。"""
    return (np.argsort(g.random((r, k)), axis=1) < on).astype(float)


def cluster_t(y, z):
    """每群一個平均數時的聚類 t 值。y、z 是 (…, 群數)，z 是 0／1。"""
    G, n1 = y.shape[-1], z.sum(-1, keepdims=True)
    m1, m0 = (z * y).sum(-1, keepdims=True) / n1, ((1 - z) * y).sum(-1, keepdims=True) / (G - n1)
    u = y - np.where(z == 1, m1, m0)
    v = ((z * u / n1) ** 2 + ((1 - z) * u / (G - n1)) ** 2).sum(-1) * G / (G - 1)
    return (m1 - m0)[..., 0] / np.sqrt(v)
