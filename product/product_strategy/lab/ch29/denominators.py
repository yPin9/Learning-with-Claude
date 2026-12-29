"""「採用率」可以是幾種數字：同一個時間點（2025-09 底），換分子和分母。"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from pslib import data
from pslib.fmt import pct, table

u = data.load("launch_attendance"); u["cal"] = u.start_week + u.weeks_since; use = int(u[u.cal == 25].active_stores.sum()); tried = int(u[(u.weeks_since == 0) & (u.cal <= 25)].started.sum())
c = data.customers(); i = data.MONTHS.index("2025-09"); a = c[(c.start_i <= i) & ~(c.churn_i <= i)]; e = data.load("mrr_events"); d = e[(e.month <= "2025-09") & e.cause.isin(["加店", "減店"])]
unit = a.set_index("customer_id").plan.map({"入門": 890, "標準": 1490, "連鎖": 1200}) * (1 - a.set_index("customer_id").discount)
grow = d[d.customer_id.isin(a.customer_id)].groupby("customer_id").mrr_delta.sum(); stores = int(a.stores.sum() + (grow / unit.reindex(grow.index)).round().sum())
paid = int(data.load("attendance_mrr").set_index("month").mrr["2025-09"] / 300)
print(f"[同一週的幾種採用率] 2025 年 9 月底，全公司約 {stores:,} 家店")
rows = [("開始過的店 ÷ 全部的店", tried, stores), ("這週在用 ÷ 開始過的店", use, tried), ("這週在用 ÷ 全部的店", use, stores), ("付費的店 ÷ 全部的店", paid, stores), ("付費的店 ÷ 這週在用的店", paid, use)]
table([[n, f"{x:,} ÷ {y:,}", pct(x / y, 0)] for n, x, y in rows], ["", "算式", ""])
