"""Ch 34 共用：從 finance.json 與人事表算出起點。單位：元；印出時換成萬。全部是虛構或假設。"""
import sys
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from ellab.data import T3, finance, people
from ellab.money import annual_cost, loaded_annual

F = finance()
ENG, OTHER, NONPAY = annual_cost(T3)
COST, ARR, CASH = ENG + OTHER + NONPAY, F["arr"], F["cash"]
BURN = (COST - ARR) / 12                                    # 平均每月淨流出
TARGET = F["board_ask"]["min_runway_months"]
W = 1e4


def gap(cash, burn=BURN, months=TARGET):
    """手上有 cash、每月流出 burn，要撐 months 個月，一年得少流出多少。"""
    return max(0, burn - cash / months) * 12
