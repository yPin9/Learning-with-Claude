"""本章共用：一頁結帳的結果，以及把百分點換成一年多少錢。"""
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from stlab import est, sim, txt, world  # noqa: E402,F401

EVEN = 0.9                                   # 打平點（百分點），Ch 7 的設定
TRIES = 340_000 / 0.586 * 52                 # 一年幾次結帳：每週約 34 萬單 ÷ 成功率 58.6% × 52
PER_POINT = TRIES * 0.01 * world.MARGIN / 1e4  # 成功率每高 1 個百分點，一年多多少毛利（萬元）


def result():
    """兩組的（成功次數, 結帳次數）與差距，差距的標準誤以人為單位（Ch 12）。"""
    df, _ = world.checkout_ab()
    old, new = df[df.arm == 0], df[df.arm == 1]
    return old, new, est.diff_ratio(old.orders, old.sessions, new.orders, new.sessions)


def net(points):
    """上線一年的淨利（萬元）。0.9 個百分點剛好付掉整合費。"""
    return (np.asarray(points) - EVEN) * PER_POINT
