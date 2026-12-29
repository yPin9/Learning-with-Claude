"""晴班 2026-12 的現況表，加上 MRR 從 2025-12 走到 2026-12 的瀑布。對不上財務表就 exit 1。
用法：python ch02/baseline.py [--from 2026-01]    --from 是瀑布的第一個月，換掉它就只印瀑布"""
import argparse, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from pslib import cohorts, data, unit
from pslib.fmt import pad, pct, table, wan

p = argparse.ArgumentParser(); p.add_argument("--from", dest="start", default="2026-01", choices=data.MONTHS[1:]); start = p.parse_args().start
c = data.customers(); m = data.mrr_matrix(); f = data.load("finance_monthly").set_index("month"); L = f.loc[data.LAST]
OPEN, now, old = "2025-12", m[data.LAST], m["2025-12"]; n = int((now > 0).sum()); new = c[c.start_month >= "2026-01"]
u = data.load("usage_monthly"); u = u[u.month == data.LAST]; top = now.sort_values(ascending=False)[:10].sum() / now.sum()
ch = cohorts.monthly_churn(); ch = ch[ch.month >= "2026-01"]; gone = c[c.churned]
short = L[["hosting_payment_ai", "support", "sales_marketing", "rd", "admin"]].sum() - L.mrr - L.jobs_revenue
rows = [
    ("付費客戶", f"{n} 家", "2026-12 月底月費大於 0", "mrr_events", "有多少家店在用；一家客戶可能有 40 店"),
    ("MRR", wan(now.sum(), 1), "同上，月費加總", "mrr_events，和財務表核對過", "收到多少現金，也不含徵才收入"),
    ("平均／中位數月費", f"{now.sum() / n:,.0f}／{now[now > 0].median():,.0f} 元", f"{n} 家付費客戶", "mrr_events", "典型客戶長什麼樣子（Ch 0）"),
    ("最大 10 家占 MRR", pct(top), "全部 MRR", "mrr_events", "這 10 家明年會不會續約"),
    ("2026 年新客戶", f"{len(new)} 家", f"2026 年第一次付費；其中 {int(new.promo.sum())} 家開年半價", "customers", f"還在的人數；{int(new.churned.sum())} 家年底前已經離開"),
    ("一年前的客戶還在", pct(((old > 0) & (now > 0)).sum() / (old > 0).sum()), f"2025-12 月底的 {int((old > 0).sum())} 家", "mrr_events", "新客戶留不留得住；他們不在分母裡"),
    ("月流失率", pct(ch.lost.sum() / ch.start.sum()), f"2026 年每月月初客戶數加總，{ch.start.sum():,}", "customers", "哪一種客戶在走、趨勢是好是壞（Ch 16）"),
    ("每家新客戶的花費", f"{unit.cac('2026-01', data.LAST):,.0f} 元", "2026 年獲客支出 ÷ 新客戶", "acquisition_spend", "找一家連鎖要多少錢；通路差距很大（Ch 15）"),
    ("當月發布過班表", pct((u.weeks_published > 0).mean()), f"{len(u)} 家付費客戶", "usage_monthly", "每一家分店都在用；這份資料只記到客戶"),
    ("流失原因有填", pct((gone.churn_reason != "未填").mean()), f"開業以來離開的 {len(gone)} 家", "customers", "填的是真正的原因（第七節）"),
    ("每月短少", wan(short), "12 月費用 − 月費 − 徵才收入", "finance_monthly", "現金哪一天用完；收款時間不同（Ch 32）"),
    ("現金", wan(L.cash_end), "2026-12 月底餘額", "finance_monthly", "能不能花；11 月先收了明年的年費"),
]
if start == "2026-01": print("[現況表] 晴班，資料到 2026-12 月底")
for a, v, d, s, no in rows if start == "2026-01" else []: print(f"  {pad(a, 18, False)}{v}｜{d}｜{s}\n      不能說：{no}")

e = data.load("mrr_events"); e = e[e.month >= start]
def part(t, cause=None):
    x = e[e.type == t] if cause is None else e[(e.type == t) & (e.cause == cause)]
    return x.mrr_delta.sum(), x.customer_id.nunique()
steps = [("新增：原價或議價", *part("new", "")), ("新增：開年半價", *part("new", "開年半價")), ("擴張：加店", *part("expansion", "加店")),
         ("擴張：加購出勤", *part("expansion", "加購出勤")), ("擴張：優惠到期", *part("expansion", "優惠到期")),
         ("減少：減店", *part("contraction")), ("流失：離開", *part("churn"))]
end = f.mrr[OPEN] + sum(x for _, x, _ in steps); gap = end - f.mrr[data.LAST]
print(f"[MRR 瀑布] {start} 到 {data.LAST} 的每一筆變動，元")
table([[f"{OPEN} 月底", "", f"{f.mrr[OPEN]:,}"], *[[a, f"{k} 家", f"{x:+,}"] for a, x, k in steps], ["推算的期末", "", f"{end:,}"], ["財務表的期末", "", f"{f.mrr[data.LAST]:,}"]], ["", "客戶", "MRR"])
if abs(gap) > 2: sys.exit(f"差 {gap:+,} 元，對不上，這張瀑布不能用")
print("  差 0 元，對得上")
