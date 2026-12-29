"""產品損益：同一份帳，換一種分攤方法就換一個結論。"""
from .data import load

PEOPLE = {"排班": 9.0, "出勤": 2.5, "徵才": 3.0, "AI 助理": 2.5}   # 研發人力（人，2026 下半年；案例設定）


def product_revenue(start="2026-07", end="2026-12"):
    f = load("finance_monthly"); f = f[(f.month >= start) & (f.month <= end)]
    e = load("mrr_events"); a = load("attendance_mrr"); a = a[(a.month >= start) & (a.month <= end)].mrr.sum()
    if f.empty: raise ValueError("期間內沒有資料")
    return {"排班": float(f.mrr.sum() - a), "出勤": float(a), "徵才": float(f.jobs_revenue.sum()), "AI 助理": 0.0}


def product_pnl(alloc="收入", start="2026-07", end="2026-12"):
    """每個產品的收入、直接成本、貢獻、分攤後損益（元，期間合計）。alloc：收入｜人力｜不分攤。"""
    if alloc not in ("收入", "人力", "不分攤"): raise ValueError(alloc)
    f = load("finance_monthly"); f = f[(f.month >= start) & (f.month <= end)]
    rev = product_revenue(start, end); tot = sum(rev.values()); ppl = sum(PEOPLE.values())
    d = load("direct_costs"); d = d[(d.month >= start) & (d.month <= end)]
    direct = d.groupby("product").amount.sum().to_dict()
    rd = {k: f.rd.sum() * v / ppl for k, v in PEOPLE.items()}
    total = f[["hosting_payment_ai", "support", "sales_marketing", "rd", "admin"]].to_numpy().sum()
    shared = total - f.rd.sum() - sum(direct.values())
    w = {"收入": {k: v / tot for k, v in rev.items()}, "人力": {k: v / ppl for k, v in PEOPLE.items()}, "不分攤": {k: 0 for k in rev}}[alloc]
    return {k: dict(revenue=rev[k], direct=direct.get(k, 0.0), rd=rd[k], contribution=rev[k] - direct.get(k, 0.0) - rd[k],
                    shared=shared * w[k], profit=rev[k] - direct.get(k, 0.0) - rd[k] - shared * w[k]) for k in rev}
