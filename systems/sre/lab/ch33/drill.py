"""還原演練：做一份備份、弄丟資料、還原，再用不變量驗證。重點在驗證要抓得到壞備份。"""
import os
import random
import shutil
import sqlite3
import sys
import tempfile

SEATS, SOLD = 60_000, 40_000
DAY = 24 * 60                                         # 分鐘；備份在凌晨 3:10，事故在下午 14:20
BACKUP_AT, BREAK_AT = 3 * 60 + 10, 14 * 60 + 20


def build(path):
    db, rng = sqlite3.connect(path), random.Random(7)
    db.executescript("CREATE TABLE orders(id INTEGER PRIMARY KEY, seat INTEGER UNIQUE, amount INTEGER, at INTEGER);"
                     "CREATE TABLE seats(id INTEGER PRIMARY KEY, order_id INTEGER);")
    db.executemany("INSERT INTO seats(id) VALUES (?)", ((i,) for i in range(1, SEATS + 1)))
    # 三十天的訂單，最後一筆落在備份前幾分鐘
    ats = sorted(rng.randint(-30 * DAY, BACKUP_AT - 3) for _ in range(SOLD))
    sell(db, 1, ats, rng)
    return db, rng


def sell(db, first_seat, ats, rng):
    for seat, at in enumerate(ats, first_seat):
        oid = db.execute("INSERT INTO orders(seat, amount, at) VALUES (?, ?, ?)", (seat, rng.choice((800, 1150, 1500)), at)).lastrowid
        db.execute("UPDATE seats SET order_id = ? WHERE id = ?", (oid, seat))
    db.commit()


def ledger(db):
    """另外一份帳：金流公司的對帳單。它不從備份來，才有資格當證人。"""
    n, total, last = db.execute("SELECT count(*), sum(amount), max(at) FROM orders").fetchone()
    return {"n": n, "total": total, "last": last}


def verify(path, want, max_age=60):
    """回傳問題清單，空的才算通過。打不開也是一種答案，不能當成跳過。"""
    if not os.path.exists(path) or os.path.getsize(path) == 0:
        return ["檔案是空的"]
    try:
        db = sqlite3.connect(f"file:{path}?mode=ro", uri=True)
        state = db.execute("PRAGMA integrity_check").fetchone()[0]
        if state != "ok":
            return ["檔案內部損毀"]
        n, total, last = db.execute("SELECT count(*), sum(amount), max(at) FROM orders").fetchone()
        out = []
        if n != want["n"]:
            out.append(f"訂單 {n:,} 筆，對帳單 {want['n']:,} 筆")
        if (total or 0) != want["total"]:
            out.append(f"金額差 {want['total'] - (total or 0):,} 元")
        if last is None or want["last"] - last > max_age:
            out.append("沒有訂單" if last is None else f"最後一筆太舊，差 {(want['last'] - last) / 60:.0f} 小時")
        lost = db.execute("SELECT count(*) FROM orders o LEFT JOIN seats s ON s.order_id = o.id WHERE s.id IS NULL").fetchone()[0]
        if lost:
            out.append(f"{lost:,} 筆訂單找不到座位")
        return out
    except sqlite3.DatabaseError:
        return ["打不開"]


def copy(db, path):
    with sqlite3.connect(path) as out:
        db.backup(out)
    out.close()


def spoil(kind, good, bad):
    shutil.copy(good, bad)
    if kind == "空檔案":
        open(bad, "w").close()
    elif kind == "上傳到一半斷線":
        os.truncate(bad, os.path.getsize(bad) // 2)
    else:
        db = sqlite3.connect(bad)
        if kind == "只有結構，沒有資料":
            db.executescript("DELETE FROM orders; UPDATE seats SET order_id = NULL;")
        elif kind == "漏了一張表的內容":
            db.execute("UPDATE seats SET order_id = NULL")
        elif kind == "其實是三天前的":
            db.execute("DELETE FROM orders WHERE at > ?", (BACKUP_AT - 3 * DAY,))
        db.commit()
        db.close()


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as d:
        live, backup, bad = (os.path.join(d, x) for x in ("live.db", "backup.db", "bad.db"))
        db, rng = build(live)
        want = ledger(db)
        copy(db, backup)
        print(f"[凌晨 3:10 的備份] {want['n']:,} 筆訂單")
        print("  還原到另一個地方，驗證：" + ("、".join(verify(backup, want)) or "全部相符"))
        print("[故意弄壞的備份，每一種都要抓得到]")
        missed = []
        for kind in ("空檔案", "上傳到一半斷線", "只有結構，沒有資料", "漏了一張表的內容", "其實是三天前的"):
            spoil(kind, backup, bad)
            found = verify(bad, want)
            print(f"  {kind}：{'、'.join(found) or '沒有發現！'}")
            if not found:
                missed.append(kind)
        sell(db, SOLD + 1, sorted(rng.randint(BACKUP_AT, BREAK_AT) for _ in range(900)), rng)
        now = ledger(db)
        print(f"[下午 2:20 出事，拿凌晨的備份整個蓋回去] 出事前有 {now['n']:,} 筆")
        print("  " + "、".join(verify(backup, now)))
        if missed:
            sys.exit(f"驗證漏掉了：{missed}")
