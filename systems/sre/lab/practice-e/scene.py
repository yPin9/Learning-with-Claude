"""造出 2027-05-12 那個下午。用法：uv run python practice-e/scene.py <資料夾>

會放進 <資料夾>/scene/：backup.db（凌晨 3:10）、live.db（14:50 的正式資料庫）、log.jsonl（3:10 之後的每一筆變更）、
requests.csv（看訂單頁的紀錄）、payments.csv（付安的對帳單）、chat.md、ticket.json（那天的變更單）。
同時把空白的作答檔放進 <資料夾>。全部是合成資料，每次產生都一樣。
"""
import bisect
import csv
import json
import random
import shutil
import sqlite3
import sys
from datetime import datetime, timedelta
from pathlib import Path

HERE = Path(__file__).resolve().parent
DAY = datetime(2027, 5, 12)
BACKUP, BREAK, NOW, SNAP = "2027-05-12 03:10:00", "2027-05-12 14:20:07", "2027-05-12 14:41:00", "2027-05-12 14:50:00"
HIT, WRONG, RIGHT = (3, 4, 5), 3200, 38                       # 被清理的三場；刪錯的列數；本來就該刪的列數
SCHEMA = """
CREATE TABLE events(id INTEGER PRIMARY KEY, name TEXT, day TEXT);
CREATE TABLE seats(id INTEGER PRIMARY KEY, event_id INTEGER, label TEXT, hold TEXT);
CREATE TABLE orders(id INTEGER PRIMARY KEY, event_id INTEGER, amount INTEGER, status TEXT, at TEXT);
CREATE TABLE order_seats(id INTEGER PRIMARY KEY, order_id INTEGER, seat_id INTEGER, gate TEXT, at TEXT);
CREATE UNIQUE INDEX one_seat_one_order ON order_seats(seat_id);
CREATE INDEX seats_of_order ON order_seats(order_id);
CREATE TABLE refunds(id INTEGER PRIMARY KEY, order_ref INTEGER, at TEXT);
CREATE TABLE outbox(id INTEGER PRIMARY KEY, order_id INTEGER, ticket_id INTEGER, sent_at TEXT);
CREATE TRIGGER mail_ticket AFTER INSERT ON order_seats
BEGIN INSERT INTO outbox(order_id, ticket_id) VALUES (NEW.order_id, NEW.id); END;
"""
CLEANUP = ("DELETE FROM order_seats WHERE order_id IN (SELECT id FROM orders WHERE event_id IN (3, 4, 5))"
           " AND order_id IN (SELECT order_id FROM refunds)")
EVENTS = [("海風音樂節", "2027-07-10"), ("舊城爵士夜", "2027-06-12"), ("夏夜三部曲 I", "2027-06-19"), ("夏夜三部曲 II", "2027-06-20"),
          ("夏夜三部曲 III", "2027-06-26"), ("山谷合唱", "2027-07-03"), ("午夜喜劇", "2027-06-18"), ("鼓與電", "2027-07-24")]
PRICE = (1800, 900, 1150, 1150, 1500, 800, 650, 1200)


def clone(db):
    out = sqlite3.connect(":memory:")
    db.backup(out)
    return out


class Scene:
    def __init__(self, seed=12):
        self.rng, self.log, self.logging = random.Random(seed), [], False
        self.db = sqlite3.connect(":memory:")
        self.db.executescript(SCHEMA)
        self.db.executemany("INSERT INTO events VALUES (?,?,?)", ((i, *e) for i, e in enumerate(EVENTS, 1)))
        self.db.executemany("INSERT INTO seats(id, event_id, label) VALUES (?,?,?)", (
            (e * 10000 + r * 100 + n, e, f"{r} 排 {n} 號") for e in range(1, 9) for r in range(1, 36) for n in range(1, 41)))
        self.open = {e: [i for i, in self.db.execute("SELECT id FROM seats WHERE event_id = ? ORDER BY id", (e,))] for e in range(1, 9)}
        self.build()

    # ── 寫入：每一筆都同時進資料庫和日誌 ──
    def write(self, at, by, op, table, row):
        q = self.db.execute
        if table == "order_seats" and op != "insert":           # 座位空出來
            back = q("SELECT seat_id FROM order_seats WHERE id = ?", (row["id"],)).fetchone()[0]
            bisect.insort(self.open[back // 10000], back)
        if table == "order_seats" and op != "delete":
            self.open[row["seat_id"] // 10000].remove(row["seat_id"])
        if op == "insert":
            q(f"INSERT INTO {table}({','.join(row)}) VALUES ({','.join('?' * len(row))})", tuple(row.values()))
        elif op == "update":
            q(f"UPDATE {table} SET {','.join(k + '=?' for k in row)} WHERE id = {row['id']}", tuple(row.values()))
        else:
            q(f"DELETE FROM {table} WHERE id = ?", (row["id"],))
        if self.logging:                                       # 刪除只記得下編號，和 PostgreSQL 的預設一樣
            self.log.append({"n": len(self.log) + 1, "at": at, "by": by, "op": op, "table": table, "row": row})

    def next(self, table):
        return self.db.execute(f"SELECT coalesce(max(id), 100000) + 1 FROM {table}").fetchone()[0]

    def sold(self):
        return sum(1400 - len(self.open[e]) for e in HIT)

    def buy(self, at, by, event, n=None):
        n = n or self.rng.choice((1, 2, 2, 2, 3, 4))
        free = self.open[event]
        start = min(int(self.rng.expovariate(1 / 60)), len(free) - n)   # 大家都從前排開始挑
        oid, tid = self.next("orders"), max(self.next("order_seats"), getattr(self, "tid", 0) + 1)
        self.write(at, by, "insert", "orders", dict(id=oid, event_id=event, amount=n * PRICE[event - 1], status="paid", at=at))
        for k, seat in enumerate(list(free[start:start + n])):
            gate = ("北門", "南門")[seat % 100 > 20] if by == "order-v2" else None
            self.tid = tid + k
            self.write(at, by, "insert", "order_seats", dict(id=tid + k, order_id=oid, seat_id=seat, gate=gate, at=at))
        sent = (datetime.fromisoformat(at) + timedelta(minutes=3)).isoformat(" ")
        self.db.execute("UPDATE outbox SET sent_at = ? WHERE order_id = ?", (sent if sent <= SNAP else None, oid))
        return oid

    def refund(self, at, by, oid):
        ev, amount, day = self.db.execute("SELECT event_id, amount, at FROM orders WHERE id = ?", (oid,)).fetchone()
        self.write(at, by, "update", "orders", dict(id=oid, event_id=ev, amount=amount, status="refunded", at=day))
        self.write(at, by, "insert", "refunds", dict(id=self.next("refunds"), order_ref=oid, at=at))
        if by == "order-v2":                                   # 新版退款時會順便放掉座位，舊版不會
            for i, in self.db.execute("SELECT id FROM order_seats WHERE order_id = ?", (oid,)).fetchall():
                self.write(at, by, "delete", "order_seats", dict(id=i))

    def rows(self, where="1"):
        return self.db.execute(f"SELECT s.* FROM order_seats s JOIN orders o ON o.id = s.order_id WHERE {where} ORDER BY s.id").fetchall()

    def build(self):
        rng, hit = self.rng, f"o.event_id IN {HIT}"
        stamp = lambda lo, hi: sorted((DAY + timedelta(seconds=rng.randint(lo * 60, hi * 60 - 1))).isoformat(" ") for _ in range(1))[0]
        size = lambda i: self.db.execute("SELECT count(*) FROM order_seats WHERE order_id = ?", (i,)).fetchone()[0]
        # 三十天的歷史。三場夏夜三部曲賣到差一點就是目標列數，其餘留給今天早上
        for at in sorted(stamp(-30 * 1440, 180) for _ in range(3150)):
            ev = rng.choice((1, 2, 3, 3, 4, 4, 5, 6, 7, 8))
            if ev not in HIT or self.sold() < WRONG + RIGHT - 170:
                self.buy(at, "order-v1", ev)
        old = [i for i, in self.db.execute(f"SELECT id FROM orders o WHERE {hit} ORDER BY id")]
        gone = rng.sample([i for i in old if size(i) == 2], 13)               # 26 列：前幾天退的款，座位沒放
        for i in sorted(gone):
            self.refund(stamp(-3 * 1440, 170), "cs-v1", i)
        self.db.execute("DELETE FROM outbox")                                  # 寄完的每晚清掉
        self.db.commit()
        self.backup, self.logging = clone(self.db), True
        # 早上：一般的買票、換座位、又退了幾筆
        todo = [(stamp(8 * 60, 14 * 60 + 18), "buy", 0) for _ in range(300)]
        todo += [(stamp(9 * 60, 14 * 60 + 10), "swap", i) for i in rng.sample([i for i in old if i not in gone and size(i) == 1], 17)]
        more = rng.sample([i for i in old if i not in gone and size(i) == 3], 4)
        todo += [(stamp(9 * 60, 13 * 60), "refund", i) for i in more]          # 12 列
        for at, what, i in sorted(todo):
            by = "order-v2" if at > "2027-05-12 13:30" and rng.random() < 0.5 else "order-v1"
            left = WRONG + RIGHT - self.sold()
            if what == "buy":
                ev = rng.choice((1, 2, 3, 3, 4, 4, 5, 6, 7, 8))
                if ev not in HIT:
                    self.buy(at, by, ev)
                elif left > 4 or left > 0 and at > "2027-05-12 14:00":
                    self.buy(at, by, ev, min(left, rng.choice((1, 2, 2, 3))))
            elif what == "swap":
                tid, oid, _, gate, t0 = self.db.execute("SELECT * FROM order_seats WHERE order_id = ?", (i,)).fetchone()
                ev = self.db.execute("SELECT event_id FROM orders WHERE id = ?", (i,)).fetchone()[0]
                self.write(at, "cs-v1", "update", "order_seats", dict(id=tid, order_id=oid, seat_id=rng.choice(self.open[ev]), gate=gate, at=t0))
            else:
                self.refund(at, "cs-v1", i)
        while (left := WRONG + RIGHT - self.sold()) > 0:
            self.buy("2027-05-12 14:18:40", "order-v2", 4, min(left, 3))
        self.db.commit()
        self.pre = clone(self.db)                                              # 刪除前那一刻
        self.lost = {r[0]: r for r in self.rows(hit)}
        ids = {i for i, in self.db.execute(CLEANUP.replace("DELETE", "SELECT id", 1))}
        assert ids == set(self.lost) and len(ids) == WRONG + RIGHT
        self.right = {r[0] for r in self.rows(hit + " AND o.status = 'refunded'")}
        assert len(self.right) == RIGHT
        for i in sorted(ids):
            self.write(BREAK, "cleanup-refunds", "delete", "order_seats", dict(id=i))
        # 刪完到 14:50：大家繼續買，前排突然空了一大片
        hurt = sorted({r[1] for k, r in self.lost.items() if k not in self.right})
        todo = [(stamp(14 * 60 + 21, 14 * 60 + 50), "buy", 0) for _ in range(72)]
        todo += [(stamp(14 * 60 + 33, 14 * 60 + 49), "refund", i) for i in rng.sample(hurt, 5)]
        again = None
        for at, what, i in sorted(todo):
            by = rng.choice(("order-v1", "order-v2"))
            if what == "refund":
                self.refund(at, "order-v2", i)
                continue
            oid = self.buy(at, by, ev := rng.choice((1, 2, 3, 3, 4, 4, 5, 6, 7, 8)))
            if ev in HIT and again is None and at > "2027-05-12 14:30":        # 有一位後來的客人馬上又退票，座位又空了
                again = oid
        self.refund("2027-05-12 14:49:30", "order-v2", again)
        self.db.commit()
        self.look()

    def look(self):
        """14:00～14:41 看訂單頁的紀錄。沒有座位的訂單，新版回 500，舊版回 200 加一片空白。"""
        rng, self.requests = self.rng, []
        old = [i for i, in self.pre.execute("SELECT id FROM orders WHERE status = 'paid' AND at < '2027-05-12 14:00' ORDER BY id")]
        hurt = {r[1] for k, r in self.lost.items() if k not in self.right}
        for s in range(14 * 3600, 14 * 3600 + 41 * 60, 4):
            at, oid = (DAY + timedelta(seconds=s + rng.random() * 3)).isoformat(" ", "seconds"), rng.choice(old)
            ver, seats = rng.choice(("v1", "v2")), self.pre.execute("SELECT count(*) FROM order_seats WHERE order_id = ?", (oid,)).fetchone()[0]
            if at >= BREAK and oid in hurt:
                seats = 0
            bad = rng.random() < 0.006 or ver == "v2" and seats == 0
            self.requests.append((at, ver, oid, 500 if bad else 200, "" if bad else seats))

    # ── 標準答案要用的東西 ──
    def want(self):
        """應該救回來的列：被刪掉、而且訂單到 14:50 仍然有效。"""
        paid = {i for i, in self.db.execute("SELECT id FROM orders WHERE status = 'paid'")}
        return {k: r for k, r in self.lost.items() if r[1] in paid}

    def clash(self):
        """座位 → (原本的訂單, 現在拿著它的訂單)。"""
        now = {r[2]: r[1] for r in self.rows()}
        return {r[2]: (r[1], now[r[2]]) for r in self.want().values() if r[2] in now}

    def ledger(self):
        n, total, last = self.db.execute("SELECT count(*), sum(amount), max(at) FROM orders").fetchone()
        return {"n": n, "total": total, "last": minutes(last)}


def minutes(at):
    return int((datetime.fromisoformat(at) - DAY).total_seconds() // 60)


def dump(db, path):
    with sqlite3.connect(path) as out:
        db.backup(out)
    out.close()


def save(sc, folder):
    folder.mkdir(parents=True, exist_ok=True)
    dump(sc.backup, folder / "backup.db")
    dump(sc.db, folder / "live.db")
    (folder / "log.jsonl").write_text("".join(json.dumps(x, ensure_ascii=False) + "\n" for x in sc.log), encoding="utf-8")
    for name, head, rows in (
            ("requests.csv", ("at", "version", "order_id", "status", "seats_shown"), sc.requests),
            ("payments.csv", ("order_id", "amount", "at"), sc.db.execute("SELECT id, amount, at FROM orders ORDER BY id"))):
        with open(folder / name, "w", encoding="utf-8", newline="") as f:
            csv.writer(f).writerows([head, *rows])
    for name in ("chat.md", "ticket.json"):
        shutil.copy(HERE / name, folder / name)


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    out = Path(sys.argv[1])
    if (out / "scene").exists():
        sys.exit(f"{out}/scene 已經有了，不覆蓋。想重來就換一個資料夾名字")
    save(Scene(), out / "scene")
    for f in sorted((HERE / "blank").iterdir()):
        if not (out / f.name).exists():
            shutil.copy(f, out / f.name)
    print(f"現場放在 {out}/scene，空白的作答檔放在 {out}")
