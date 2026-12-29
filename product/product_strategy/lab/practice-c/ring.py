"""讀「鐘聲」的資料。只整理欄位，不算任何指標；cohorts.survival 要的 age、churned 已經備好。"""
import sys
from pathlib import Path
HERE = Path(__file__).resolve().parent; sys.path.insert(0, str(HERE.parent))
import numpy as np
import pandas as pd

KINDS = ["個人教室", "補習班", "連鎖體系"]
SERVICE = {"個人教室": 70, "補習班": 190, "連鎖體系": 1900}      # 每家每月直接服務成本，元（假設）
PAY_RATE, DISCOUNT = .025, .12                                    # 手續費占月費、年折現率（假設）
FIRST, LAST = "2025-12", "2026-12"


def _read(name):
    d = pd.read_csv(HERE / "data" / f"{name}.csv", keep_default_na=False)
    if d.empty: raise ValueError(f"{name}.csv 沒有資料")
    return d


def load():
    """回傳 dict：c 客戶、m 月費（列＝客戶、欄＝月份）、spend 獲客支出、survey 問卷、ai 加購。"""
    c, m = _read("customers"), _read("mrr").set_index("customer_id"); pos = {k: i for i, k in enumerate(m.columns)}
    c["start_i"] = c.start_month.map(pos); c["churned"] = c.end_month != ""; c["end_i"] = [pos[x] if x else 999 for x in c.end_month]
    c["age"] = np.where(c.churned, c.end_i, len(pos) - 1) - c.start_i                 # 觀察到的月數
    return dict(c=c.set_index("customer_id", drop=False), m=m, spend=_read("spend"), survey=_read("survey"), ai=_read("ai_addon"))


def margin(mrr, kind):
    return mrr * (1 - PAY_RATE) - SERVICE[kind]


def churn(c, months, start="2026-01", end="2026-12"):
    """期間的月流失率＝離開家數 ÷ 各月月初家數加總。"""
    pos = {k: i for i, k in enumerate(months)}; T = range(pos[start], pos[end] + 1)
    return sum(int((c.end_i == t).sum()) for t in T) / sum(int(((c.start_i < t) & (c.end_i >= t)).sum()) for t in T)
