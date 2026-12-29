"""Ch 13 共用：2,000 人的演練名單，以及幾種分派方式。每一列是一次分派，1＝送卡。"""
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from stlab import est, sim, txt, world  # noqa: E402,F401


def roster(n=2_000, seed=13):
    """從活躍使用者抽 n 人。y0、y1 是打開工廠才看得到的兩個世界。"""
    df, truth = world.card_observational()
    keep = np.random.default_rng(seed).choice(len(df), n, replace=False)
    h = truth.hidden
    return df.iloc[keep].reset_index(drop=True), h.y0.to_numpy()[keep].astype(float), h.y1.to_numpy()[keep].astype(float)


def complete(g, r, n):
    """完全隨機：每次剛好一半的人送卡。"""
    return (np.argsort(g.random((r, n)), axis=1) < n // 2).astype(float)


def blocked(key, size):
    """區組：照 key 排好，每 size 個相鄰的人一組，組內抽一半。"""
    order = np.argsort(key, kind="stable")

    def assign(g, r, n):
        z = np.empty((r, n))
        z[:, order] = (np.argsort(g.random((r, n // size, size)), axis=2) < size // 2).reshape(r, n)
        return z
    return assign


def strata(label):
    """分層：每一層內各自完全隨機。label 是每個人屬於哪一層。"""
    groups = [np.flatnonzero(label == v) for v in np.unique(label)]

    def assign(g, r, n):
        z = np.empty((r, n))
        for i in groups:
            z[:, i] = complete(g, r, len(i))
        return z
    return assign


def diff(z, y0, y1):
    """看得到的差距：送卡組的 y1 平均 − 對照組的 y0 平均。"""
    return (z @ y1) / z.sum(1) - ((1 - z) @ y0) / (1 - z).sum(1)


def neyman(z, y0, y1):
    """只用看得到的資料算的標準誤：√(s1²/n1 + s0²/n0)。"""
    n1, n0 = z.sum(1), (1 - z).sum(1)
    v1 = (z @ y1 ** 2 - (z @ y1) ** 2 / n1) / (n1 - 1)
    v0 = ((1 - z) @ y0 ** 2 - ((1 - z) @ y0) ** 2 / n0) / (n0 - 1)
    return np.sqrt(v1 / n1 + v0 / n0)
