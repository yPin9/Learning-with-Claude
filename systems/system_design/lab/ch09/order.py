"""同樣三個欄位，順序不同。用同一個查詢比較，再看它對別的查詢有沒有用。"""
import sys

sys.path.insert(0, ".")
from ch09.pages import steps
from ch09.plans import Q
from sdlab import db
from sdlab.stats import table

con = db.build(indexes=[]); day = Q["Q5 報表：某天簽收"]
all_day = ("SELECT parcel_id, status, occurred_at FROM events WHERE occurred_at>=? AND occurred_at<?", ("2026-12-20", "2026-12-21"))
rows = []
for cols in ("tenant_id, status, occurred_at", "tenant_id, occurred_at, status", "occurred_at, tenant_id, status"):
    con.execute(f"CREATE INDEX x ON events({cols}, parcel_id)")
    hit = db.plan(con, *day)[0]; used = hit[hit.index("("):] if "(" in hit else "整個掃過"
    rows.append((cols, f"{steps(con, *day):,}", f"{steps(con, *all_day):,}", used)); con.execute("DROP INDEX x")
n = len(con.execute(*day).fetchall())
print(f"Q5（店家 3、12/20、簽收）結果 {n} 列；全平台同一天的事件 {len(con.execute(*all_day).fetchall()):,} 列")
table(rows, ["索引欄位順序", "Q5 步數", "全平台某天", "Q5 用索引縮小範圍的條件"], right=(1, 2))
