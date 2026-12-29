"""三個候選指標共用的定義。健康客戶＝當月至少 WEEKS 週發布班表，而且看過班表的員工超過 SEEN。"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from pslib import data

WEEKS, SEEN, AHEAD = 3, .5, 6                     # AHEAD＝往後看幾個月


def panel():
    """一列＝一家客戶的一個月；kept＝半年後還在（只對看得到半年後的月份有意義，其餘是空值）。"""
    c = data.customers(); u = data.load("usage_monthly").merge(c[["customer_id", "segment", "start_month", "start_i", "churn_i", "promo"]], how="inner")
    u["i"] = u.month.map({m: k for k, m in enumerate(data.MONTHS)}); u["healthy"] = healthy(u)
    u["kept"] = (u.churn_i.isna() | (u.churn_i - u.i > AHEAD)).astype(object).where(u.i + AHEAD <= len(data.MONTHS) - 1, None)
    n = int((data.mrr_matrix()[data.LAST] > 0).sum()); got = int((u.month == data.LAST).sum())
    if n != got: sys.exit(f"使用紀錄有 {got} 家，付費客戶有 {n} 家，對不起來")
    return u


def healthy(u, weeks=WEEKS, seen=SEEN):
    if not 1 <= weeks <= 4: raise ValueError("一個月最多記錄 4 週，門檻要在 1 到 4 之間")
    return (u.weeks_published >= weeks) & (u.staff_seen_rate > seen)
