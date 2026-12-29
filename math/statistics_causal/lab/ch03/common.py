"""本章共用：一張 3×3 的小表，以及持卡人的利潤。"""
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from stlab import sim, txt, world  # noqa: E402,F401

# 一位使用者：X＝這週幾單、Y＝下週幾單（都只有 0、1、2）。格子是兩件事一起發生的機率
JOINT = np.array([[0.20, 0.08, 0.02],
                  [0.08, 0.24, 0.08],
                  [0.02, 0.08, 0.20]])
VAL = np.arange(3)


def ev(f):
    """期望值：每一格的 f(x, y) 乘上那一格的機率，全部加起來。"""
    return sum(JOINT[x, y] * f(x, y) for x in VAL for y in VAL)


def pairs(g, n):
    """照這張表抽 n 個人，回傳 (這週, 下週)。"""
    cell = np.searchsorted(JOINT.ravel().cumsum(), g.random(n) * JOINT.sum(), side="right")
    return cell // 3, cell % 3


def card_profit():
    """現在的持卡人：沒卡時的單數 y0、有卡時的單數 y1、每四週替公司賺多少 z。y0 是打開答案才有的。"""
    df, t = world.card_observational()
    on = (df.card == 1).to_numpy()
    y0, y1 = t.hidden.y0.to_numpy()[on], t.hidden.y1.to_numpy()[on]
    return y0, y1, world.CARD_FEE - world.SHIP_FEE * y1 + world.MARGIN * (y1 - y0)
