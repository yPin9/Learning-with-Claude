"""本章共用：讀資料、算「打平要多幾單」。"""
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from stlab import est, sim, txt, world  # noqa: E402,F401

FEE, SHIP, MARGIN = world.CARD_FEE, world.SHIP_FEE, world.MARGIN
SEEN = ["orders_pre", "tenure", "dist", "office"]  # 辦卡之前就知道的欄位


def profit(extra, orders):
    """每位持卡人每四週替公司多賺多少：月費 − 免掉的外送費 ＋ 多出來的單的毛利。"""
    return FEE - SHIP * orders + MARGIN * extra


def adjusted(df):
    """用迴歸扣掉 SEEN 這幾欄的差異之後，持卡與未持卡差幾單（做法見 Ch 20）。"""
    return est.ols(df.orders, np.column_stack([df.card, np.ones(len(df)), df[SEEN]])).at(0)
