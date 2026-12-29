"""從客戶明細重建收款與預收。共用函式；第 34 章也用。前提：年繳在簽約或續約當月一次收 12 個月，中途加店補收到期前的差額。"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import numpy as np
from pslib import data

M = data.MONTHS; N = len(M); COST = ["hosting_payment_ai", "support", "sales_marketing", "rd", "admin"]
fin = data.load("finance_monthly").set_index("month"); mrr = data.mrr_matrix(); cust = data.customers().set_index("customer_id")
OFF = .15                                                        # 11 月年繳活動打八五折
PREPAY = float(fin.of_which_prepay_campaign.sum()); BASE = PREPAY / 12 / (1 - OFF)   # 參加活動的客戶，照原價每月該付多少


def one(cid):
    """一家年繳客戶：每月的（簽約或補收的金額, 當月服務掉的金額, 月底預收餘額）。"""
    r = cust.loc[cid]
    if r.billing != "年繳": raise ValueError(f"{cid} 不是年繳")
    lv = mrr.loc[cid].to_numpy(float); paid, used, left, bal = np.zeros(N), np.zeros(N), np.zeros(N), 0.0
    for j in range(int(r.start_i), N if not r.churned else int(r.churn_i)):
        k = (j - int(r.start_i)) % 12; paid[j] = lv[j] * 12 if k == 0 else max(0.0, lv[j] - lv[j - 1]) * (12 - k)
        bal += paid[j]; used[j] = bal / (12 - k); bal -= used[j]; left[j] = bal          # 手上的錢平均分給這一期剩下的月份
    return paid, used, left


ANNUAL = cust.index[cust.billing == "年繳"]
_a = np.array([one(i) for i in ANNUAL]); paid, used, left = _a.sum(0)          # 年繳客戶合計
monthly = mrr.loc[mrr.index.difference(ANNUAL)].to_numpy(float).sum(0)          # 月繳客戶當月付的
NOV, DEC = N - 2, N - 1
owed_campaign = np.zeros(N); owed_campaign[NOV], owed_campaign[DEC] = PREPAY * 11 / 12, PREPAY * 10 / 12
cash = paid + monthly + fin.jobs_revenue.to_numpy(float); cash[NOV] += PREPAY - BASE; cash[DEC] -= BASE     # 參加活動的人不再月月付
gap = np.abs(cash - fin.cash_from_customers.to_numpy(float)).max()
if gap > 1000: sys.exit(f"重建的收款和財務表差 {gap:,.0f} 元，後面都不要信")          # 目前差 900 元，只出現在 2026-12
revenue = used + monthly + fin.jobs_revenue.to_numpy(float); revenue[NOV:] -= BASE * OFF     # 認列收入：照實際成交價，一個月認一份
costs = fin[COST].sum(axis=1).to_numpy(float); owed = left + owed_campaign


def renewals():
    """每個日曆月（1–12）有多少年繳月費要續約；以 2026-12 還在的客戶計。"""
    out = np.zeros(13)
    for i in ANNUAL:
        if not cust.churned[i]: out[int(cust.start_month[i][5:])] += mrr.loc[i].iloc[-1]
    return out
