"""Ch 38 共用。起點沿用 Ch 34 的現金模型；這裡只加上「離開要付的錢」與「第幾個月才有感」。全部是虛構或假設，不是法律意見。"""
import sys
from datetime import date, datetime, timedelta
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parent), str(HERE.parent / "ch34")]
from ellab.money import is_mass_layoff, loaded_annual, notice_days, severance_new_system, years_of_service
from freeze import AREAS, STAFF, after
from money34 import BURN, CASH, F, W, gap

MONTHS = [(y, m) for y in (2027, 2028) for m in range(1, 13)]
STAFF_ALL = sum(F["headcount"].values())                      # 108 人；假設同一廠場、全部算勞工


def month_end(y, m):
    return (date(y + m // 12, m % 12 + 1, 1) - timedelta(1))


def cash_if_nothing(y, m):
    """什麼都不做，那個月底剩多少現金（Ch 34 的口徑：12/31 的 4,800 萬，每月平均流出）。"""
    return CASH - BURN * ((y - 2027) * 12 + m)
