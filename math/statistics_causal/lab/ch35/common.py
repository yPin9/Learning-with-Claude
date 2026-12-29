"""本章共用：讀試辦資料、算權重、算缺口、造更多座城市。y 的單位是百單。"""
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from stlab import est, sim, txt, world  # noqa: E402,F401

START, WEEKS = 56, 80
GROW = 2.4 * (1 - np.exp(-np.arange(1, WEEKS - START + 1) / 5))  # 工廠的效果：慢慢長到 2.4
rms = lambda v: float(np.sqrt(np.mean(np.square(v))))


def pilot():
    """試辦資料：(週, 區) 的矩陣，第 0 行是試辦區。另外回傳封著的答案。"""
    df, truth = world.one_region()
    return df.drop(columns="week").to_numpy(), truth


def gap(Y, i=0, pool=None, start=START, fit=est.synth, since=0):
    """第 i 區減去它的合成版。權重只用 since～start 週決定。回傳 (每週的缺口, 權重)。"""
    pool = [j for j in range(1, Y.shape[1]) if j != i] if pool is None else list(pool)
    w = fit(Y[since:start, i], Y[since:start][:, pool])
    return Y[:, i] - Y[:, pool] @ w, w


def did(Y, start=START):
    """每一區同樣重，再扣掉本來的差距。回傳每週的缺口。"""
    d = Y[:, 0] - Y[:, 1:].mean(1)
    return d - d[:start].mean()


def city(g, kind="mix", effect=1.0, donors=24, start=START, weeks=WEEKS, full=False):
    """照 world.one_region 的機制另造一座城市。effect 是效果的倍數（0＝沒有效果）。
    kind："mix" 試辦區真的是三區的混合；"alike" 試辦區和其他區同一種來歷；"big" 試辦區比誰都大、比誰都敏感。
    full=True 時連敏感度與三股共同起伏一起回傳。"""
    t = np.arange(weeks)
    f = np.vstack([0.06 * t, 2.2 * np.sin(2 * np.pi * t / 52), np.cumsum(g.normal(0, 0.45, weeks))])
    load, level = g.uniform([0.4, 0.3, 0.2], [1.6, 1.5, 1.4], (donors + 1, 3)), g.uniform(14, 34, donors + 1)
    if kind == "mix":
        w = np.array([0.5, 0.3, 0.2])
        load[0], level[0] = w @ load[1:4], w @ level[1:4]
    elif kind == "big":
        load[0], level[0] = [1.9, 1.8, 1.7], 38
    elif kind != "alike":
        raise ValueError(kind)
    Y = (level[:, None] + load @ f + g.normal(0, 0.35, (donors + 1, weeks))).T
    Y[start:, 0] += effect * 2.4 * (1 - np.exp(-np.arange(1, weeks - start + 1) / 5))
    return (Y, load, f) if full else Y
