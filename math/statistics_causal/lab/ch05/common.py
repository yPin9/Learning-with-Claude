"""本章共用：六十萬人的母體。真實公司的抽樣調查看不到整個母體，這裡為了對答案才全部造出來。"""
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from stlab import est, sim, txt, world  # noqa: E402,F401


def population(n=600_000):
    """回傳 DataFrame：spend 是每人四週消費（NT$），orders_pre 是再前四週的單數，app_opens 是開 App 次數。"""
    return world.card_observational(n=n, seed=50)[0]


def sg(v, digits=0):
    """帶正負號的整數，避免印出 -0。"""
    v = round(float(v), digits)
    return f"{v if v else 0:+.{digits}f}"
