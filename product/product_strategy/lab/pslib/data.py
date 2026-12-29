"""讀共用資料。口徑（全課一致，見 BIBLE 第 4 節）都定義在這裡。"""
from pathlib import Path
import numpy as np
import pandas as pd

DATA = Path(__file__).resolve().parents[1] / "data"
MONTHS = [f"{y}-{m:02d}" for y in (2024, 2025, 2026) for m in range(1, 13)]
NOW = "2027-01-04"          # 案例裡的「今天」，資料到 2026-12 月底
LAST = MONTHS[-1]
SEGMENTS = ["單店", "多店", "連鎖", "診所"]
SERVICE = {"單店": 118, "多店": 260, "連鎖": 1650, "診所": 110}   # 每家每月直接服務成本（元，客服與主機；假設）
PAY_RATE = 0.022            # 金流手續費占收入（假設）
AI_USD_IN, AI_USD_OUT, TWD = 3.0, 15.0, 32.0   # 每百萬 token 美元、匯率（假設）
BUDGET = 600                # 2027 年可投入新選項的額度，萬元（案例設定）
CAPACITY = 78               # 一季可規劃的工程產能，人週＝13 人 × 12 週 × 50%（案例設定）
_TEXT = {"start_month": str, "churn_month": str, "pos_connected_month": str, "churn_reason": str, "month": str}


def load(name):
    """讀 data/<name>.csv；空白的文字欄是空字串，不是 NaN。"""
    df = pd.read_csv(DATA / f"{name}.csv", keep_default_na=False, na_values=[""])
    if df.empty:
        raise ValueError(f"{name}.csv 沒有資料")
    for c in df.columns:
        if df[c].dtype == object or pd.api.types.is_string_dtype(df[c]) or c in _TEXT:
            df[c] = df[c].astype(object).where(df[c].notna(), "")
    return df


def segment(industry, stores):
    """全課的四個區隔。行業是診所就歸診所，其餘看簽約時的店數。"""
    if industry == "診所": return "診所"
    return "連鎖" if stores >= 5 else "多店" if stores >= 2 else "單店"


def customers():
    c = load("customers")
    c["segment"] = [segment(i, s) for i, s in zip(c.industry, c.stores)]
    pos = {m: k for k, m in enumerate(MONTHS)}
    c["start_i"] = c.start_month.map(pos)
    c["churn_i"] = [pos[m] if m else np.nan for m in c.churn_month]
    c["age"] = np.where(c.churn_i.isna(), len(MONTHS) - 1 - c.start_i, c.churn_i - c.start_i).astype(int)  # 觀察到的月數
    c["churned"] = c.churn_i.notna()
    return c


def mrr_matrix():
    """列＝customer_id，欄＝月份，值＝該月底 MRR（未開始或已流失是 0）。"""
    e = load("mrr_events")
    m = e.pivot_table(index="customer_id", columns="month", values="mrr_delta", aggfunc="sum", fill_value=0)
    return m.reindex(columns=MONTHS, fill_value=0).cumsum(axis=1).clip(lower=0)


def ai_cost(u):
    """每列 AI 用量的模型成本（元）。單價是案例假設，不代表任何供應商的現價。"""
    return (u.input_tokens * AI_USD_IN + u.output_tokens * AI_USD_OUT) / 1e6 * TWD
