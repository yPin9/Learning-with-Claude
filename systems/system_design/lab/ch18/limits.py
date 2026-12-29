"""限流的額度訂多少會誤傷誰？只有 30 天總次數，所以算的是「假設集中在幾分鐘內」的情境。"""
import sys

sys.path.insert(0, ".")
from sdlab import costs
from sdlab.stats import table

day = sorted(((int(r["calls_30d"]) / 30, r["tenant_id"]) for r in costs.read("api_usage.csv")), reverse=True)
print(f"[{len(day)} 家用 API 的店家] 最大一家 {day[0][1]} 一天 {day[0][0]:,.0f} 次，平均每秒 {day[0][0] / 86_400:.2f} 次")
rows = []
for minutes in (1_440, 60, 10, 1):
    rows.append((f"{minutes:,} 分鐘內問完", *(sum(n / minutes / 60 > cap for n, _ in day) for cap in (2, 10, 50))))
table(rows, ["一天的量集中在", "超過每秒 2 次", "10 次", "50 次"], right=(1, 2, 3))
