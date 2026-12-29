"""客服找包裹：九成是單號（D09 事後統計）。先看手上的資料庫做得到什麼，再談搜尋服務。"""
import sys

sys.path.insert(0, ".")
from ch09.pages import steps
from ch10.fit import ADDR
from sdlab import db
from sdlab.stats import table

con = db.build(5_000)
con.execute("CREATE VIRTUAL TABLE addr USING fts5(body, tokenize='trigram')"); con.executemany("INSERT INTO addr(rowid, body) VALUES(?,?)", ADDR.items())
no = con.execute("SELECT tracking_no FROM parcels WHERE id=777").fetchone()[0]; tail = no[-5:]


def go(name, sql, arg):
    n = len(con.execute(sql, (arg,)).fetchall()); return name, f"{n:,} 件", f"{steps(con, sql, (arg,)):,}", db.plan(con, sql, (arg,))[0][:58]


TAIL = "SELECT id FROM parcels WHERE substr(tracking_no, -5)=?"
rows = [go("完整單號", "SELECT id FROM parcels WHERE tracking_no=?", no), go("單號末五碼", TAIL, tail)]
con.execute("CREATE INDEX parcels_tail ON parcels(substr(tracking_no, -5))")
rows += [go("單號末五碼＋一個索引", TAIL, tail), go("地址片段「管理室」", "SELECT rowid FROM addr WHERE addr MATCH ?", '"管理室"'),
         go("地址片段「花蓮」", "SELECT rowid FROM addr WHERE addr MATCH ?", '"花蓮"')]
table(rows, ["客服輸入", "找到", "步數", "計畫"], right=(1, 2))
print(f"地址裡真的有「花蓮」的：{sum('花蓮' in a for a in ADDR.values()):,} 件")
