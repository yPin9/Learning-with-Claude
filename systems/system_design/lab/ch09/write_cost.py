"""索引的寫入代價：同樣寫 20,000 筆事件，索引不同，花幾步、改到幾個不同的葉頁。"""
import sys

sys.path.insert(0, ".")
from ch09.pages import locate
from sdlab import db
from sdlab.stats import table

IX = {"events_parcel": "parcel_id", "events_tenant": "tenant_id",
      "events_history": "parcel_id, occurred_at, status, location", "events_report": "tenant_id, status, occurred_at, parcel_id",
      "events_place": "location, occurred_at", "events_got": "received_at"}
src = db.build(); ROWS = src.execute("SELECT * FROM events ORDER BY id").fetchall(); LAST = 1_000


def run(names):
    import sqlite3
    con = sqlite3.connect(":memory:"); con.executescript(db.TABLES)
    for n in names: con.execute(f"CREATE INDEX {n} ON events({IX[n]})")
    ticks = 0
    def tick():
        nonlocal ticks; ticks += 1; return 0
    con.executemany("INSERT INTO events VALUES(?,?,?,?,?,?,?)", ROWS[:-20_000])
    con.set_progress_handler(tick, 100); con.executemany("INSERT INTO events VALUES(?,?,?,?,?,?,?)", ROWS[-20_000:]); con.set_progress_handler(None, 0)
    recent = range(len(ROWS) - LAST + 1, len(ROWS) + 1); touched = {}
    for n in ["events", *names]:
        where = locate(con, "events", n, "rowid" if n == "events" else IX[n] + ", rowid"); touched[n] = len({where[r] for r in recent})
    return ticks * 100, touched


SETS = {"沒有索引": [], "現在的兩個": ["events_parcel", "events_tenant"], "新的兩個": ["events_history", "events_report"],
        "新的＋地點": ["events_history", "events_report", "events_place"], "新的＋地點＋收到時間": ["events_history", "events_report", "events_place", "events_got"]}
rows = []
for name, names in SETS.items():
    s, t = run(names); rows.append((name, f"{s / 20_000:.0f}", sum(t.values()), " ".join(str(v) for v in t.values())))
table(rows, ["事件表的索引", "每筆步數", f"最後 {LAST:,} 筆改到幾個葉頁", "表與各索引分別"], right=(1, 2))
