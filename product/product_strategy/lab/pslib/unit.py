"""單位經濟：獲客成本、貢獻毛利、回收期、終身價值。每個函式都把口徑寫在名字或參數裡。"""
import numpy as np
from .cohorts import survival, fit_sbg, sbg_survival
from .data import PAY_RATE, SERVICE, customers, load, mrr_matrix


def spend(start, end, channels=None, items=None):
    s = load("acquisition_spend"); s = s[(s.month >= start) & (s.month <= end)]
    if channels is not None: s = s[s.channel.isin(channels)]
    if items is not None: s = s[s["item"].isin(items)]
    if s.empty: raise ValueError("這段期間沒有獲客支出")
    return float(s.amount.sum())


def cac(start, end, channels=None, items=None, c=None):
    """期間支出 ÷ 期間新客。items=["廣告"] 就是常見的「只算廣告」版本。"""
    c = customers() if c is None else c
    n = c[(c.start_month >= start) & (c.start_month <= end)]
    if channels is not None: n = n[n.channel.isin(channels)]
    if len(n) == 0: raise ValueError("這段期間沒有新客")
    return spend(start, end, channels, items) / len(n)


def allocate_cac(start, end, c=None):
    """把每個通路的支出按新客數分給區隔，回傳 {區隔: CAC}。業務通路按店數分，其餘按家數分。"""
    c = customers() if c is None else c
    n = c[(c.start_month >= start) & (c.start_month <= end)]
    tot = dict.fromkeys(n.segment.unique(), 0.0)
    for ch, g in n.groupby("channel"):
        w = g.stores if ch == "業務" else g.stores * 0 + 1
        for seg, x in (spend(start, end, [ch]) * w / w.sum()).groupby(g.segment).sum().items(): tot[seg] += float(x)
    return {k: v / int((n.segment == k).sum()) for k, v in tot.items()}


def margin(mrr, seg):
    """每家每月貢獻毛利＝MRR − 手續費 − 直接服務成本。"""
    return mrr * (1 - PAY_RATE) - SERVICE[seg]


def ltv_formula(arpa, gross_margin, churn):
    """最常見的公式：月毛利 ÷ 月流失率。前提是流失率固定、無限長、不折現。"""
    if churn <= 0: raise ValueError("流失率是 0 時公式沒有意義")
    return arpa * gross_margin / churn


def ltv_observed(c, monthly_margin, horizon=24, annual_rate=0.12):
    """只算 horizon 個月內、用存活曲線加權並折現的毛利；不外推。"""
    s = survival(c, horizon)[:-1]
    if np.isnan(s).any(): raise ValueError(f"沒有客戶能觀察到第 {horizon} 個月")
    return float((s * monthly_margin / (1 + annual_rate) ** (np.arange(horizon) / 12)).sum())


def ltv_sbg(c, monthly_margin, horizon=60, annual_rate=0.12):
    a, b = fit_sbg(c); s = sbg_survival(a, b, horizon - 1)
    return float((s * monthly_margin / (1 + annual_rate) ** (np.arange(horizon) / 12)).sum())


def payback(cac_, monthly_margin, surv=None, limit=60):
    """回收期（月）。給 surv 就把中途離開的人算進去；limit 內回不來就回 None。"""
    got = 0.0
    for t in range(limit):
        p = 1.0 if surv is None else (surv[t] if t < len(surv) else np.nan)
        if p != p: return None
        got += monthly_margin * p
        if got >= cac_: return t + 1
    return None


def snapshot(month="2026-12"):
    """某月底每個區隔：家數、MRR、平均 MRR、每家貢獻毛利。"""
    m = mrr_matrix()[month]; c = customers().set_index("customer_id"); m = m[m > 0]
    g = m.groupby(c.segment.reindex(m.index))
    return {s: dict(n=int(x.size), mrr=float(x.sum()), arpa=float(x.mean()), margin=margin(float(x.mean()), s)) for s, x in g}
