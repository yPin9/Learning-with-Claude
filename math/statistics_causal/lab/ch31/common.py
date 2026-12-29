"""Ch 31 共用：把分批上線的長表攤成「區 × 週」，和兩群相減的 DiD。"""
import sys
from pathlib import Path
from typing import NamedTuple

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from stlab import est, sim, txt, world  # noqa: E402,F401


class Panel(NamedTuple):
    Y: np.ndarray       # 40 區 × 60 週
    who: np.ndarray     # 每一區屬於哪一批
    effect: np.ndarray  # 答案：每一格真正的效果


def panel(**kw):
    df, truth = world.rollout(**kw)
    wide = lambda v: v.to_numpy().reshape(world.REGIONS, -1)
    return Panel(wide(df.y), wide(df.cohort)[:, 0], wide(truth.hidden.effect))


def weeks(a, b):
    """第 a 週到第 b 週（含）是哪幾欄。"""
    return slice(a - 1, b)


def change(Y, before, after):
    """每一區一個數字：上線後的平均 − 上線前的平均。"""
    return Y[:, after].mean(1) - Y[:, before].mean(1)


def did(treated, control, before, after):
    return est.diff(change(control, before, after), change(treated, before, after))


def wobble(g, shape, rho=0.5, sd=7.0):
    """同一區前後週相關的起伏，和 world.rollout 用的是同一種。shape 最後一軸是週。"""
    e = g.normal(0, sd, shape)
    e[..., 0] /= np.sqrt(1 - rho ** 2)
    for k in range(1, shape[-1]):
        e[..., k] += rho * e[..., k - 1]
    return e
