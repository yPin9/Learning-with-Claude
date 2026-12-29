"""流失、世代留存、存活曲線、淨收入留存。沒觀察到的格子一律是 NaN，不是 0。"""
import numpy as np
import pandas as pd
from scipy.optimize import minimize
from scipy.special import betaln
from .data import MONTHS, customers, mrr_matrix


def monthly_churn(c=None):
    """每月流失率＝當月離開 ÷ 月初客戶數。回傳 DataFrame(month, start, lost, rate)。"""
    c = customers() if c is None else c
    out = []
    for i, m in enumerate(MONTHS[1:], 1):
        alive = c[(c.start_i < i) & ~(c.churn_i < i)]
        lost = int((alive.churn_i == i).sum())
        out.append((m, len(alive), lost, lost / len(alive) if len(alive) else np.nan))
    return pd.DataFrame(out, columns=["month", "start", "lost", "rate"])


def survival(c, horizon=24):
    """Kaplan–Meier 存活率：S[t]＝撐過第 t 個月的比例。處理「還沒到期的人」（右設限）。
    某個 t 沒有人可觀察時回 NaN。"""
    if len(c) == 0: raise ValueError("這一群沒有客戶")
    s, out = 1.0, [1.0]
    for t in range(1, horizon + 1):
        risk = int((c.age >= t).sum())
        died = int((c.churned & (c.age == t)).sum())
        s = np.nan if risk == 0 or s != s else s * (1 - died / risk)
        out.append(s)
    return np.array(out)


def cohort_table(c, months=(1, 3, 6, 12), by="Q"):
    """世代留存表：每個開始期間的客戶，滿 k 個月時還在的比例；尚未全員滿 k 個月的格子是 NaN。"""
    end = len(MONTHS) - 1
    key = c.start_month if by == "M" else c.start_month.str[:4] + "Q" + ((c.start_month.str[5:].astype(int) - 1) // 3 + 1).astype(str)
    rows = {}
    for k, g in c.groupby(key):
        rows[k] = [len(g)] + [np.nan if g.start_i.max() + t > end else float(((g.churn_i.isna()) | (g.churn_i - g.start_i > t)).mean()) for t in months]
    return pd.DataFrame.from_dict(rows, orient="index", columns=["n", *[f"M{t}" for t in months]])


def revenue_retention(ids=None, start="2025-12", end="2026-12", m=None):
    """回傳 dict(nrr, grr, base, survivors_only)。
    nrr＝期初那批客戶期末的 MRR ÷ 期初 MRR；grr 把每家封頂在期初金額；
    survivors_only 是常見的錯誤算法：分母只放期末還在的客戶。"""
    m = mrr_matrix() if m is None else m
    if ids is not None: m = m.loc[m.index.isin(ids)]
    a, b = m[start], m[end]; base = a > 0
    if not base.any(): raise ValueError("期初沒有任何付費客戶")
    a, b = a[base], b[base]
    return dict(nrr=b.sum() / a.sum(), grr=np.minimum(a, b).sum() / a.sum(), base=int(base.sum()),
                survivors_only=b[b > 0].sum() / a[b > 0].sum())


def fit_sbg(c):
    """shifted-beta-geometric（Fader & Hardie 2007）：每家有自己的流失率，服從 Beta(a, b)。
    回傳 (a, b)。平均流失率 a/(a+b)；a、b 越小，客戶之間差異越大。"""
    died = c[c.churned].age.to_numpy(); alive = c[~c.churned].age.to_numpy()
    if len(died) < 5: raise ValueError("流失太少，配不出模型")
    def nll(p):
        a, b = np.exp(p)
        return -(betaln(a + 1, b + died - 1) - betaln(a, b)).sum() - (betaln(a, b + alive) - betaln(a, b)).sum()
    r = minimize(nll, [0, 2], method="Nelder-Mead")
    return tuple(np.exp(r.x))


def sbg_survival(a, b, horizon):
    t = np.arange(1, horizon + 1)
    return np.concatenate([[1.0], np.cumprod((b + t - 1) / (a + b + t - 1))])
