"""流失原因：填答率，以及這個欄位分不分得出不同的人。"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from pslib import data
from pslib.fmt import pct, table

c = data.customers(); g = c[c.churned]; ORDER = ["太貴", "沒在用", "歇業", "換別家", "未填"]
print(f"[誰有填] 開業以來離開 {len(g)} 家")
def rate(x): return pct((x.churn_reason != "未填").mean()) if len(x) >= 30 else "太少，不算比例"
table([[s, len(x), *[int((x.churn_reason == r).sum()) for r in ORDER], rate(x)] for s in data.SEGMENTS for x in [g[g.segment == s]]], ["區隔", "離開", *ORDER, "有填"])

u = data.load("usage_monthly").sort_values("month").groupby("customer_id").tail(1).set_index("customer_id").weeks_published
g = g.assign(last=g.customer_id.map(u))
if g["last"].isna().any(): sys.exit("有離開的客戶找不到使用紀錄")
print("[離開前最後一個月，發布了幾週班表]")
table([[r, len(x), pct((x["last"] == 0).mean(), 0), pct((x["last"] <= 1).mean(), 0), f"{x['last'].mean():.1f} 週"] for r in ORDER for x in [g[g.churn_reason == r]]], ["填的原因", "家數", "0 週", "1 週以下", "平均"])
live = data.load("usage_monthly"); live = live[(live.month == data.LAST) & live.customer_id.isin(c[~c.churned].customer_id)]
print(f"  對照：還在的 {len(live)} 家，2026-12 平均 {live.weeks_published.mean():.1f} 週")
