"""六種直覺的救法，各弄丟誰的東西。用法：uv run python practice-e/naive.py"""
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parent), str(HERE)]
from ch02.text import pad                                               # noqa: E402
from check import database                                              # noqa: E402
from scene import BREAK, BACKUP, Scene, clone, dump                     # noqa: E402

COLS = "id, order_id, seat_id, gate, at"


def put(db, rows, how):
    db.executemany(f"INSERT OR {how} INTO order_seats({COLS}) VALUES (?,?,?,?,?)", rows)
    db.commit()
    return db


def ways(sc):
    night = sc.backup.execute(f"SELECT {COLS} FROM order_seats").fetchall()
    return {"什麼都不做": clone(sc.db),
            "凌晨的備份，整座換回去": clone(sc.backup),
            "重放到刪除前一刻，整座換回去": clone(sc.pre),
            "只用凌晨的備份補，撞到就蓋掉": put(clone(sc.db), night, "REPLACE"),
            "備份加日誌，撞到就蓋掉": put(clone(sc.db), sc.lost.values(), "REPLACE"),
            "備份加日誌，撞到就跳過": put(clone(sc.db), sc.lost.values(), "IGNORE")}


def score(db, sc):
    ids = lambda q: {i for i, in db.execute(q)}
    want = sc.want()
    rows = {r for r in db.execute(f"SELECT {COLS} FROM order_seats")}
    late = {r for r in sc.rows() if r[4] > BREAK}
    orders = ids("SELECT id FROM orders")
    new = lambda lo, hi: [i for i, in sc.db.execute("SELECT id FROM orders WHERE at > ? AND at <= ?", (lo, hi))]
    am, pm = new(BACKUP, BREAK), new(BREAK, "9")
    known = {o for o, in sc.db.execute("SELECT order_id FROM outbox WHERE sent_at IS NULL")}
    mail = ids("SELECT DISTINCT order_id FROM outbox WHERE sent_at IS NULL") - known
    return (f"{sum(r in rows for r in want.values()):,}/{len(want):,}", f"{sum(i in orders for i in am)}/{len(am)}",
            f"{sum(i in orders for i in pm)}/{len(pm)}", f"{len(late & rows)}/{len(late)}", f"{len(mail):,}")


def main():
    sc = Scene()
    head = ("救回的座位", "刪除前的新訂單", "刪除後的新訂單", "後來的人的座位", "多寄的信")
    print("  " + pad("做法", 32) + "".join(pad(h, 16) for h in head) + "檢查器")
    bad = 0
    with tempfile.TemporaryDirectory() as t:
        for i, (name, db) in enumerate(ways(sc).items()):
            path = Path(t) / f"{i}.db"
            dump(db, path)
            found = database(path, {}, sc)[0]
            bad += not found
            print("  " + pad(name, 32) + "".join(pad(x, 16) for x in score(db, sc)) + ("沒抓到！" if not found else f"{len(found)} 個問題"))
    return bad


if __name__ == "__main__":
    sys.exit(main())
