"""回頭看出勤加購 2025-04 上市：誰付了錢、誰只是用了。買了沒有是從月費反推的，再和財務用的出勤月費核對。"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from pslib import data
from pslib.fmt import pct, table

LIST, ATT = {"入門": 890, "標準": 1490, "連鎖": 1200}, 300          # 每店每月牌價
UP, HALF, NOW = "2025-04", "2025-09", data.LAST

c = data.customers().set_index("customer_id"); e = data.load("mrr_events")
new = e[e.type == "new"].set_index("customer_id").mrr_delta
c["tick"] = new * (1 + c.promo) / c.stores - c.plan.map(LIST) * (1 - c.discount) > ATT / 2      # 簽約時就勾了出勤
c["later"] = e[e.cause == "加購出勤"].set_index("customer_id").month                             # 之後才加購的月份
if c[c.start_month < UP].tick.any(): sys.exit("上市前就有人買出勤，反推錯了")
i = data.MONTHS.index(UP); old = c[(c.start_month < UP) & ~(c.churn_i < i)]; fresh = lambda end: c[(c.start_month >= UP) & (c.start_month <= end)]
paid = data.load("attendance_mrr").set_index("month").mrr / ATT


def rows(end):
    f = fresh(end); a, b = int((old.later <= end).sum()), int(f.tick.sum())
    return [[f"上市時的老客戶（到 {end}）", len(old), a, pct(a / len(old))], [f"上市後才來的（到 {end}）", len(f), b, pct(b / len(f))]]


print("[誰付了錢] 2025-04 上市的出勤加購，每店每月 300 元")
table(rows(HALF) + rows(NOW), ["", "客戶", "買了", "占"])
u = data.load("launch_attendance"); u = u.assign(cal=u.start_week + u.weeks_since); week = u.groupby("cal").active_stores.sum(); start = u[u.weeks_since == 0]
beta = start[start.source == "試用名單"].started.sum()
print(f"[用的和付的] 前 26 週有 {start.started.sum()} 家店開始用（試用名單 {beta}）；第 25 週有 {week[25]} 家店在用；同一個月付費的是 {paid[HALF]:.0f} 家店")
d = data.load("direct_costs"); d = d[d["product"] == "出勤"].set_index("month").amount
rev = paid * ATT
for a, b, name in ((UP, HALF, "頭半年"), (UP, NOW, "到現在 21 個月")):
    print(f"[帳] {name}：月費合計 {rev[a:b].sum():,.0f} 元，直接成本 {d[a:b].sum():,} 元（不含研發）")
