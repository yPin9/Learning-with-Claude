"""檢查器用的城市與改版。這一支是答案卷，交件之前不要讀。"""
import sys
from pathlib import Path

import numpy as np
from scipy import stats

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from stlab import sim, txt, world  # noqa: E402,F401


def history(seed=10):
    """上一季的紀錄：每人兩週消費（NT$）。預設種子就是 Ch 4、Ch 6 用的那兩萬人。"""
    df, _ = world.checkout_ab(seed=seed)
    return df.spend[df.arm == 0].to_numpy(float)


def _zeros(y, share, g):
    """把一部分人改成沒下單，直到 0 元的人占 share。"""
    now = (y == 0).mean()
    return np.where((y > 0) & (g.random(len(y)) < (share - now) / (1 - now)), 0, y)


def cities(seed=2027):
    """三座城市，各約兩萬人。new 比較多人沒下單；flat 沒什麼大戶，但中間的人花得多。"""
    g = np.random.default_rng(seed)
    y = history(seed + 1)
    flat = history(seed + 2) ** 0.75
    return dict(甲城=y, 乙城=_zeros(history(seed + 3), 0.36, g), 丙城=(flat * 310 / np.median(flat)).round())


def releases(seed=2027):
    """三種改版。回傳 {名稱: (舊版的人, 新版的人)}，都是整座城市。"""
    g = np.random.default_rng(seed + 9)
    y = history(seed + 4)
    tip = (y == 0) & (g.random(len(y)) < 0.30)  # 三成沒下單的人，下了一張普通的單
    one = np.exp(np.log(230) + 0.55 * g.normal(size=len(y))).round()
    big = np.quantile(y, 0.97)
    return dict(沒有效果=(y, y), 首單提示=(y, np.where(tip, one, y)),
                團購滿額送=(y, np.where(y > big, y * 1.6, y * 0.96)))  # 和 ch04/swap.py 同一個機制


TARGETS = {
    "平均": lambda x, cap: x.mean(),
    "封頂平均": lambda x, cap: np.minimum(x, cap).mean(),
    "中位數": lambda x, cap: np.median(x),
    "中段平均": lambda x, cap: stats.trim_mean(x, 0.25),
    "幾何平均": lambda x, cap: np.expm1(np.log1p(x).mean()),
}
