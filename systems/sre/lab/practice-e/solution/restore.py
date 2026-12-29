"""示範解答：只加不改。用法：uv run python practice-e/solution/restore.py <資料夾> [second|first|none]

讀 <資料夾>/scene/，寫出 <資料夾>/restored.db 與 handoff.csv。
第二個參數是「兩個人都有票的座位先給誰」：後來的人（預設，不動現況）、原本的人、先不給（鎖住）。
"""
import csv
import json
import os
import shutil
import sqlite3
import sys
from pathlib import Path

SCRIPT = "cleanup-refunds"


def replay(backup, log, stop):
    """從凌晨的備份往前重放，停在第 stop 筆之前。用一份備份的複本，不碰原檔。"""
    db = sqlite3.connect(":memory:")
    with sqlite3.connect(backup) as src:
        src.backup(db)
    src.close()
    for (kind, name) in db.execute("SELECT type, name FROM sqlite_master WHERE type = 'trigger'").fetchall():
        db.execute(f"DROP TRIGGER {name}")                       # 重放是在算過去的樣子，不該觸發任何動作
    for x in log:
        if x["n"] >= stop:
            break
        t, row = x["table"], x["row"]
        if x["op"] == "delete":
            db.execute(f"DELETE FROM {t} WHERE id = ?", (row["id"],))
        elif x["op"] == "insert":
            db.execute(f"INSERT INTO {t}({','.join(row)}) VALUES ({','.join('?' * len(row))})", tuple(row.values()))
        else:
            db.execute(f"UPDATE {t} SET {','.join(k + ' = ?' for k in row)} WHERE id = ?", (*row.values(), row["id"]))
    return db


def main(folder, keep="second"):
    folder, scene = Path(folder), Path(folder) / "scene"
    log = [json.loads(x) for x in (scene / "log.jsonl").read_text(encoding="utf-8").splitlines()]
    cut = [x for x in log if x["by"] == SCRIPT and x["op"] == "delete"]
    before = replay(scene / "backup.db", log, cut[0]["n"])       # 日誌只記得編號，內容要從刪除前的樣子找
    lost = [before.execute("SELECT id, order_id, seat_id, gate, at FROM order_seats WHERE id = ?", (x["row"]["id"],)).fetchone() for x in cut]
    assert None not in lost, "有刪掉的列在備份加日誌裡找不到"

    tmp = folder / "restored.tmp"
    shutil.copy(scene / "live.db", tmp)                          # 從現在的樣子開始，後來的訂單才都還在
    db = sqlite3.connect(tmp)
    paid = {i for i, in db.execute("SELECT id FROM orders WHERE status = 'paid'")}
    now = {s: (t, o) for t, o, s in db.execute("SELECT id, order_id, seat_id FROM order_seats")}
    add, clash = [], []
    for r in lost:
        if r[1] not in paid:                                     # 本來就退了款，或事故之後才退的
            continue
        (clash if r[2] in now else add).append(r)
    with db:                                                     # 一個交易：要嘛全部，要嘛都沒有
        if keep != "second":
            db.executemany("DELETE FROM order_seats WHERE id = ?", [(now[r[2]][0],) for r in clash])
        if keep == "first":
            add += clash
        if keep == "none":
            db.executemany("UPDATE seats SET hold = '等營運決定' WHERE id = ?", [(r[2],) for r in clash])
        mail = db.execute("SELECT coalesce(max(id), 0) FROM outbox").fetchone()[0]
        db.executemany("INSERT INTO order_seats(id, order_id, seat_id, gate, at) VALUES (?,?,?,?,?)", add)
        n = db.execute("DELETE FROM outbox WHERE id > ? AND sent_at IS NULL", (mail,)).rowcount
        assert n == len(add), "被觸發的信和加回去的列數不一樣"
    db.close()
    os.replace(tmp, folder / "restored.db")
    with open(folder / "handoff.csv", "w", encoding="utf-8", newline="") as f:
        w = csv.writer(f)
        w.writerow("seat_id,first_order,second_order,now,ask,by,moved_to,approved_by".split(","))
        for r in sorted(clash, key=lambda r: r[2]):
            w.writerow([r[2], r[1], now[r[2]][1], keep, "宗翰", "2027-05-12 17:00", "", ""])
    print(f"日誌裡刪了 {len(cut):,} 列；訂單已退款、不救 {len(cut) - len(add) - (len(clash) if keep != 'first' else 0):,} 列；"
          f"加回去 {len(add):,} 列；攔下 {n:,} 封重複的信；兩個人都有票的座位 {len(clash)} 個，列進名單")


if __name__ == "__main__":
    if len(sys.argv) not in (2, 3) or sys.argv[2:] and sys.argv[2] not in ("second", "first", "none"):
        sys.exit(__doc__)
    main(*sys.argv[1:])
