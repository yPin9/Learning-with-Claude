"""把沒人讀的物流商原始訊息（每筆 1,200 bytes）移出事件表：表小幾倍，查詢頁有沒有變快？"""
import sqlite3
import sys

sys.path.insert(0, ".")
from ch09.pages import locate, size
from sdlab import case, db
from sdlab.stats import mean, table

RAW = 1_200
src = db.build(6_000); ROWS = src.execute("SELECT id, parcel_id, status, occurred_at, location FROM events ORDER BY id").fetchall()


def build(wide):
    con = sqlite3.connect(":memory:")
    con.execute(f"CREATE TABLE e(id INTEGER PRIMARY KEY, parcel_id INT, status TEXT, occurred_at TEXT, location TEXT, rest BLOB{', raw BLOB' if wide else ''})")
    rest = case.ROW_BYTES - RAW - 60                     # 其他欄位補到一筆約 300 bytes，和案例一致
    con.executemany(f"INSERT INTO e VALUES(?,?,?,?,?,zeroblob({rest}){f',zeroblob({RAW})' if wide else ''})", ROWS)
    return con


out = []
for name, con in (("寬：原始訊息在同一列", build(True)), ("窄：移出去", build(False))):
    where = locate(con, "e", "e", "rowid"); by = {}
    for r in ROWS: by.setdefault(r[1], set()).add(where[r[0]])
    n, b = size(con, "e"); out.append((name, f"{n:,}", f"{b / len(ROWS):,.0f}", f"{mean([len(s) for s in by.values()]):.1f}"))
table(out, ["事件表", "整張掃要讀幾頁", "每列位元組", "一件的歷程碰幾頁"], right=(1, 2, 3))
day = case.PARCELS_PER_MONTH * case.EVENTS_PER_PARCEL
print("[換成案例的大小] 主庫記憶體 64 GB")
gb = lambda months, row: months * day * (row + case.INDEX_BYTES) / 1e9
table([(n, f"{case.db_gb() * (row + case.INDEX_BYTES) / (case.ROW_BYTES + case.INDEX_BYTES):,.0f} GB", f"{gb(1, row):.0f} GB") for n, row in (("寬", case.ROW_BYTES), ("窄", case.ROW_BYTES - RAW))],
      ["事件表＋索引", "28 個月全部", "最近 30 天"], right=(1, 2))
