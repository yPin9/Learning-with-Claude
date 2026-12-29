"""本章共用：店家專業攝影的資料。改版的真效果寫在 EFFECT，審稿的人看不到它。"""
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from stlab import est, sim, txt, world  # noqa: E402,F401

EFFECT, STORES, SLOTS = 0.04, 4_200, 600
COST, WEEKS_PAID = 2_400, 26          # 拍一家多少錢；照片大約半年後要重拍


def stores(seed=41):
    """一列一家店。before／after 是拍照前、後八週的單數，earlier 是更早的八週。
    drive（店主多積極）沒有欄位：積極的店比較會報名、本來就在成長、也比較不會停業。"""
    g = np.random.default_rng(seed)
    region, drive = g.integers(0, 40, STORES), g.normal(size=STORES)
    size = 8 * 81 * np.exp(0.6 * g.normal(size=STORES) - 0.18)
    pace = 0.02 + 0.11 * drive + 0.03 * g.normal(size=40)[region]            # 每八週成長幾成，本來就這樣
    apply = g.random(STORES) < 1 / (1 + np.exp(1.3 - 1.1 * drive))
    rank = g.permutation(40)[region]                                          # 攝影師一區一區跑，區的順序是抽的
    line = np.lexsort((g.random(STORES), rank, ~apply))
    photo = np.zeros(STORES, bool); photo[line[:SLOTS]] = True
    shut = g.random(STORES) < 1 / (1 + np.exp(3.3 + 1.0 * drive))
    earlier, before = g.poisson(size * np.exp(-pace)), g.poisson(size)
    after = np.where(shut, 0, g.poisson(size * np.exp(pace + np.log1p(EFFECT) * photo)))
    return pd.DataFrame(dict(region=region, apply=apply, photo=photo, shut=shut, earlier=earlier, before=before, after=after))


def compare(df, was, now, by_region=True):
    """有拍的店平均成長幾 %，減掉沒拍的。by_region：標準誤以區為單位（攝影師整區整區排）。"""
    grow = 100 * (df[now] / df[was] - 1)
    X = np.column_stack([df.photo, np.ones(len(df))])
    return est.ols(grow, X, groups=df.region if by_region else None).at(0)


def even():
    """要讓一家店的單數多幾 %，才付得起拍照的錢。"""
    return 100 * COST / (81 * WEEKS_PAID * world.MARGIN)
