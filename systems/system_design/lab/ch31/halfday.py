"""半天的實驗：資料庫表當佇列，撐不撐得住需要的量？
這裡用 SQLite 示範實驗怎麼設計。正式環境要在 PostgreSQL 上重做：多個工作者搶同一張表時的行為不一樣。
每台電腦的速度不同，所以預設只印「夠不夠」；加 --show 看你這台的數字。"""
import sqlite3
import sys
import tempfile
import time
from pathlib import Path

sys.path.insert(0, ".")
from sdlab import case

MARGIN = 3
e = case.ELEPHANT
NEED = case.per_second(case.NOTICES_PER_PARCEL)[1] + case.per_second(case.NOTICES_PER_PARCEL, e["parcels_per_month"], e["peak_day"])[1]


def measure(backlog, n=3_000):
    """先塞 backlog 則積壓，再量每秒能做幾次「寫事件＋排入一則」與「取一則＋標成完成」。每次各一個交易，不併批。"""
    with tempfile.TemporaryDirectory() as d:
        con = sqlite3.connect(Path(d) / "q.db", isolation_level=None)
        con.executescript("PRAGMA journal_mode=WAL; PRAGMA synchronous=FULL; CREATE TABLE events(id INTEGER PRIMARY KEY, body TEXT);"
                          "CREATE TABLE outbox(id INTEGER PRIMARY KEY, event_id INTEGER, done INTEGER NOT NULL DEFAULT 0);"
                          "CREATE INDEX waiting ON outbox(id) WHERE done = 0; BEGIN;")
        con.executemany("INSERT INTO outbox(event_id) VALUES(?)", ((i,) for i in range(backlog))); con.execute("COMMIT")
        t = time.perf_counter()
        for i in range(n):
            con.execute("BEGIN"); k = con.execute("INSERT INTO events(body) VALUES(?)", ("x" * 300,)).lastrowid
            con.execute("INSERT INTO outbox(event_id) VALUES(?)", (k,)); con.execute("COMMIT")
        put = n / (time.perf_counter() - t); t = time.perf_counter()
        for i in range(n):
            con.execute("UPDATE outbox SET done = 1 WHERE id = (SELECT id FROM outbox WHERE done = 0 ORDER BY id LIMIT 1)")
        take = n / (time.perf_counter() - t); con.close()
    return put, take


if __name__ == "__main__":
    goal = NEED * MARGIN
    print(f"實驗前先寫好：檔期加大象每秒 {NEED:.0f} 則，留 {MARGIN} 倍餘裕，門檻是每秒 {goal:.0f} 則")
    ok = True
    for backlog in (0, 300_000):
        put, take = measure(backlog); good = min(put, take) >= goal; ok &= good
        print(f"  已積壓 {backlog:>7,} 則：排入{'夠' if put >= goal else '不夠'}，取出{'夠' if take >= goal else '不夠'}" + (f"（每秒 {put:,.0f}／{take:,.0f}）" if "--show" in sys.argv else ""))
    print("結論：量是門檻，不是分數；過了就不再拿來比高低" if ok else "結論：沒過門檻，這個選項淘汰")
    sys.exit(not ok)
