"""Ch 19 共用：八折券的帳、代理指標的斜率，以及 world.coupon_longterm 的快速版（只要總和，不要每週）。"""
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from stlab import est, sim, txt, world  # noqa: E402,F401

MARGIN, COUPON = 60, 50  # 每單毛利；八折券平均每單折掉多少（本章設定）
STRUCT = 22 * 0.030  # 工廠裡「多養成一天習慣」在第 5～26 週真正帶來的單數


def money(early, late, used):
    """每發一個人，半年賺多少：多出來的單 × 毛利 − 前三週用掉的折扣。"""
    return MARGIN * (early + late) - COUPON * used


def slope(late, *cols):
    """late 對 cols 迴歸，回傳第一欄的係數與全部係數。"""
    f = est.ols(late, np.column_stack([np.ones(len(late)), *cols]))
    return f.b[1], f.b


POOL = world._people(np.random.default_rng(0), 200_000)[2]  # 二十萬人的真正需求（每四週期望單數），公司看不到


def quick(g, n, boost, leak=0.0, novelty=0.30):
    """回傳 (arm, 習慣天數, 第 5～26 週單數, 真正需求)。機制和工廠相同；整段的單數一次抽完，所以快。"""
    lam, arm, w = POOL[g.integers(0, len(POOL), n)], g.integers(0, 2, n), np.arange(5, 27)
    p = np.clip(0.035 * lam, 0, 0.6)
    habit = g.binomial(28, p) + g.binomial(3, boost, n) * arm
    base = lam / 4 + 0.030 * (habit - 28 * p)
    extra = novelty * np.exp(-(w - 1) / 2.0) + leak  # 拿券的人每週另外多（少）幾單
    total = 22 * base + arm * extra.sum()
    low = base + arm * min(extra.min(), 0) < 0.01  # 只有這些人會碰到「每週不能低於 0.01」的下限
    total[low] = np.clip(base[low, None] + arm[low, None] * extra, 0.01, None).sum(1)
    return arm, habit, g.poisson(total), lam


def jump(v, arm):
    return v[arm == 1].mean() - v[arm == 0].mean()
