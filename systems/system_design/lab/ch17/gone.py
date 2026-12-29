"""刪掉以後，真的不見了嗎？用真的 SQLite 檔案：DELETE 之後直接搜檔案的位元組，再看備份，再從備份還原。"""
import re
import shutil
import sqlite3
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, ".")
from sdlab.stats import table

GONE, OTHER, EACH = "T0835", "T0001", 2_000
PHONE = re.compile(rb"0988\d{6}")                    # 離開的店家，收件人電話都用這四碼開頭，方便在檔案裡找


def build(path):
    con = sqlite3.connect(path); con.execute("PRAGMA secure_delete = OFF")      # 有些發行版預設會覆寫，這裡固定成不覆寫
    con.executescript("CREATE TABLE parcels(id INTEGER PRIMARY KEY, tenant TEXT, phone TEXT); CREATE INDEX by_tenant ON parcels(tenant); CREATE TABLE erased(tenant TEXT PRIMARY KEY, day INTEGER);")
    con.executemany("INSERT INTO parcels(tenant, phone) VALUES(?,?)", [(t, f"{h}{i:06d}") for i in range(EACH) for t, h in ((GONE, "0988"), (OTHER, "0912"))]); con.commit(); return con


def rows(con): return con.execute("SELECT count(*) FROM parcels WHERE tenant = ?", (GONE,)).fetchone()[0]


def main():
    with tempfile.TemporaryDirectory() as d:
        live, copy, back = (Path(d) / n for n in ("live.db", "backup.db", "restored.db")); con = build(live); out = []
        look = lambda what, con, path: out.append((what, f"{rows(con):,}" if con else "－", f"{len(set(PHONE.findall(path.read_bytes()))):,}"))
        look("刪除前", con, live); con.close(); shutil.copy(live, copy)                                      # 昨晚的備份
        con = sqlite3.connect(live); con.execute("PRAGMA secure_delete = OFF")
        con.execute("DELETE FROM parcels WHERE tenant = ?", (GONE,)); con.execute("INSERT INTO erased VALUES(?, 0)", (GONE,)); con.commit(); look("DELETE 並提交之後", con, live)
        con.execute("VACUUM"); look("VACUUM 重寫整個檔案之後", con, live); con.close(); look("昨晚的備份檔", None, copy)
        shutil.copy(copy, back); con = sqlite3.connect(back); look("三週後從那份備份還原", con, back)
        ledger = [GONE]                                                                                     # 刪除名冊放在資料庫之外，才不會跟著一起回到過去
        for t in ledger: con.execute("DELETE FROM parcels WHERE tenant = ?", (t,))
        con.commit(); con.execute("VACUUM"); look("還原後照刪除名冊重做一次", con, back); con.close()
    print(f"[{GONE} 的 {EACH:,} 個收件人電話，還在不在？]"); table(out, ["時間點", "SQL 查得到", "檔案裡找得到"], right=(1, 2))


if __name__ == "__main__": main()
