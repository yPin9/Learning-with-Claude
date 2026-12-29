"""Ch 15 共用：每天進來多少人、把「看一次」畫成一條路徑。"""
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from stlab import est, sim, txt, world  # noqa: E402,F401

SE14 = 0.373  # 一頁結帳跑滿 14 天、四萬人的標準誤（百分點）
FRAC = np.r_[1 - np.exp(-np.arange(1, 14) / 4.5), 1.0]  # 第 1～14 天結束時，累積到全部人數的幾成


def paths(g, reps, frac, effect=0.0, se=SE14):
    """模擬很多個實驗。回傳每次檢查時的 (估計值, 標準誤)，形狀 (reps, 檢查次數)。
    新進來的人和之前的人無關，所以把一段一段的獨立晃動加起來就是整條路徑。"""
    frac = np.asarray(frac, float)
    step = np.diff(np.r_[0, frac])
    b = np.cumsum(g.normal(size=(reps, len(frac))) * np.sqrt(step), axis=1)  # 累積總和，變異 ＝ 累積人數比例
    return effect + se * b / frac, se / np.sqrt(frac)


def first(hit):
    """每一列第一次為真的位置；整列都沒有就回傳 -1。"""
    return np.where(hit.any(1), hit.argmax(1), -1)
