"""把一家客戶從頭到尾看一遍。用法：python ch00/one_customer.py [customer_id ...]"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from pslib import data

ids = [int(x) for x in sys.argv[1:]] or [1331]
c = data.customers().set_index("customer_id"); e = data.load("mrr_events"); u = data.load("usage_monthly")
for i in ids:
    if i not in c.index: sys.exit(f"沒有編號 {i} 的客戶")
    r = c.loc[i]
    print(f"[客戶 {i}] {r.segment}｜{r.industry}｜簽約時 {r.stores} 店、{r.staff} 人｜{r.channel}｜{r.plan}方案｜折扣 {r.discount:.0%}｜{r.billing}"
          + ("｜開年半價" if r.promo else ""))
    total = 0
    for x in e[e.customer_id == i].itertuples():
        total += x.mrr_delta; print(f"  {x.month}  {x.type:<11}{x.mrr_delta:>+8,}  → 月費 {total:>7,}  {x.cause}".rstrip())
    print("  每月發布班表的週數", " ".join(map(str, u[u.customer_id == i].weeks_published)))
    print("  現在：" + (f"{r.churn_month} 離開，填的原因是「{r.churn_reason}」" if r.churned else "還在使用"))
