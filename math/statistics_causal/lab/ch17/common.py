"""Ch 17 共用：把 world.dispatch 的排隊機制拆出來，讓我們能自己決定每區每個半小時用哪種派法。"""
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from stlab import est, sim, txt, world  # noqa: E402,F401

DAYS, R, T = 14, world.REGIONS, 24  # 14 天、40 區、每天 24 個半小時（10:00–22:00）
CLOCK = [f"{10 + k // 2}:{30 * (k % 2):02d}" for k in range(T)]


def city(seed, days=DAYS, uneven=0.0):
    """需求、外送員與雜訊，和派法無關。每一列是一天的一個區，每一欄是一個半小時。
    工廠裡每一區的「單數對外送員」比例都一樣；uneven 讓各區長期不同（有的區一直缺人），比較像現實。"""
    g, hour, cells = np.random.default_rng(seed), 10 + np.arange(T) / 2, R * days
    curve = 26 + 30 * np.exp(-((hour - 12.2) / 0.9) ** 2) + 36 * np.exp(-((hour - 18.4) / 1.2) ** 2)
    demand = g.poisson(curve * np.exp(np.tile(world.REGION_EFFECT, days) - 0.03)[:, None], (cells, T))
    crew, wobble = 45.0 * np.exp(np.tile(world.REGION_EFFECT, days)), g.normal(0, 1.2, (cells, T))
    return demand, crew * np.exp(np.tile(g.normal(0, uneven, R), days)), wobble


def run(town, new, save=0.28, detour=1.5):
    """new 是每格有幾單用新法。回傳 (舊法訂單的平均分鐘, 新法訂單的平均分鐘)。save＝detour＝0 就是 A/A。"""
    demand, crew, wobble = town
    queue, wait = np.zeros(len(demand)), np.zeros(demand.shape)
    for k in range(T):  # 做不完的工作留到下一格
        queue = np.maximum(0, queue + demand[:, k] - save * new[:, k] - crew)
        wait[:, k] = 30 * queue / crew
    return 28 + wait + wobble, 28 + wait + wobble + detour


def blocks(g, size, cells=R * DAYS, shift=False):
    """切換式：每 size 格擲一次銅板。shift 讓每個區每天的切換時間隨機錯開。回傳 (派法, 區塊編號)。"""
    off = g.integers(0, size, cells) if shift else np.zeros(cells, int)
    b = (np.arange(T) + off[:, None]) // size
    coin = g.integers(0, 2, (cells, T + 1))
    return np.take_along_axis(coin, b, 1), b + (T + 1) * np.arange(cells)[:, None]


def wmean(y, w):
    return (y * w).sum() / w.sum()


def truth(town, **kw):
    d = town[0]
    return wmean(run(town, d, **kw)[1], d) - wmean(run(town, 0 * d, **kw)[0], d)


def gap(y, d, a, keep=None):
    """新法格子 − 舊法格子的平均送達分鐘：先在同一個時刻裡比，再照那個時刻的總單數合併。"""
    w = d if keep is None else d * keep
    n1, n0 = (w * a).sum(0), (w * (1 - a)).sum(0)
    ok = (n1 > 0) & (n0 > 0)
    diff = (y * w * a).sum(0)[ok] / n1[ok] - (y * w * (1 - a)).sum(0)[ok] / n0[ok]
    return wmean(diff, d.sum(0)[ok])


for _s in (11, 5):  # 拆出來的機制必須和工廠一模一樣
    _d, _t = world.dispatch("all_new", seed=_s)[0], city(_s)
    assert np.allclose(run(_t, _t[0])[1].ravel().round(2), _d.minutes_new)
