"""追一件包裹：查詢頁實際跑的三條查詢、八筆事件、發生與收到差多久。"""
import sys
from datetime import datetime

sys.path.insert(0, ".")
from sdlab import db
from sdlab.stats import pct, table

PAGE = [("用單號找包裹", "SELECT id, tenant_id FROM parcels WHERE tracking_no = ?"),
        ("撈這件的事件", "SELECT id, status, occurred_at, received_at, location FROM events WHERE parcel_id = ? ORDER BY occurred_at"),
        ("店家名稱", "SELECT name FROM tenants WHERE id = ?")]
con = db.build(); at = datetime.fromisoformat
gap = lambda a, b: (at(b) - at(a)).total_seconds() / 60

# 挑一件「晚發生的先收到」的包裹來看，並數一數有多少件是這樣
seen, swapped = {}, []
for pid, r in con.execute("SELECT parcel_id, received_at FROM events ORDER BY parcel_id, occurred_at"): seen.setdefault(pid, []).append(r)
swapped = [p for p, r in seen.items() if r != sorted(r)]
if not swapped: sys.exit("沒有任何亂序的包裹，資料不對")
pid = min(swapped); no = con.execute("SELECT tracking_no FROM parcels WHERE id = ?", (pid,)).fetchone()[0]
ten = con.execute(PAGE[0][1], (no,)).fetchone()[1]
print(f"單號 {no}，查詢頁跑三條查詢")
for (name, sql), arg in zip(PAGE, (no, pid, ten)): print(f"  {name}：{'；'.join(db.plan(con, sql, (arg,)))}")
rows = con.execute(PAGE[1][1], (pid,)).fetchall()
table([(i, s, a[5:16], b[5:16], f"{gap(a, b):.0f} 分") for i, s, a, b, _ in rows], ["事件列號", "狀態", "發生", "收到", "差"], right=(0, 4))
ids = [r[0] for r in rows]; total = con.execute("SELECT COUNT(*) FROM events").fetchone()[0]
print(f"八筆散在第 {min(ids):,} 到第 {max(ids):,} 列之間（整張表 {total:,} 列）")
g = [gap(a, b) for a, b in con.execute("SELECT occurred_at, received_at FROM events")]
print(f"全部事件從發生到收到：中位數 {pct(g, 50):.0f} 分，p95 {pct(g, 95):.0f} 分；{len(swapped):,} 件（{len(swapped) / len(seen):.0%}）至少有一筆順序顛倒")
