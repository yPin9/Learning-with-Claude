"""寫資料庫和送通知之間當機會怎樣。五種做法跑同一批事件，每個空隙有 1% 的機率當機；當機後從頭重來。
「收件人」是另一個系統，所以它收到幾則不會跟著我們的交易回復。"""
import sqlite3
import sys
from collections import Counter

sys.path.insert(0, ".")
from sdlab.faults import Crash, Faults
from sdlab.stats import table

N, P = 5_000, .01


class Phone:
    """供應商＋收件人。dedupe=True 時，同一個編號只會真的送出一次。"""
    def __init__(self, dedupe=False): self.got, self.dedupe = Counter(), dedupe

    def send(self, key):
        if not (self.dedupe and self.got[key]): self.got[key] += 1


def new_db():
    con = sqlite3.connect(":memory:", isolation_level=None)
    con.executescript("CREATE TABLE events(id INTEGER PRIMARY KEY); CREATE TABLE outbox(id INTEGER PRIMARY KEY, event_id INTEGER UNIQUE, state TEXT DEFAULT 'waiting'); CREATE INDEX waiting ON outbox(id) WHERE state = 'waiting';")
    return con


def last(con): return con.execute("SELECT coalesce(max(id), 0) FROM events").fetchone()[0]      # 重跑時從寫到的地方接下去，不然事件會重複


def write_then_send(con, phone, f, e):
    con.execute("INSERT INTO events VALUES(?)", (e,)); f.at("中間"); phone.send(e)


def send_then_write(con, phone, f, e):
    phone.send(e); f.at("中間"); con.execute("INSERT INTO events VALUES(?)", (e,))


def write_both(con, phone, f, e):
    """事件和待辦在同一筆交易：要嘛都有，要嘛都沒有。"""
    con.execute("BEGIN")
    try:
        con.execute("INSERT INTO events VALUES(?)", (e,)); f.at("中間"); con.execute("INSERT INTO outbox(event_id) VALUES(?)", (e,)); con.execute("COMMIT")
    except Crash:
        if con.in_transaction: con.execute("ROLLBACK")    # 程序死掉時，資料庫會自己把沒提交的收回
        raise


def relay(con, phone, f, first_mark=False):
    """搬運工：一則一則送。first_mark=True 是先記「送出中」再送，寧可漏不要重複。"""
    while row := con.execute("SELECT id, event_id FROM outbox WHERE state = 'waiting' ORDER BY id LIMIT 1").fetchone():
        if first_mark: con.execute("UPDATE outbox SET state = 'sending' WHERE id = ?", row[:1]); f.at("搬運")
        phone.send(row[1])
        f.at("送完")
        con.execute("UPDATE outbox SET state = 'sent' WHERE id = ?", row[:1])


def restart(job, f):
    while True:
        try: job(); return
        except Crash: pass


def run(write, dedupe=False, outbox=False, first_mark=False, seed=1):
    con, phone, f = new_db(), Phone(dedupe), Faults(seed, 中間=P, 搬運=P, 送完=P)
    def batch():
        for e in range(last(con) + 1, N + 1): write(con, phone, f, e)
    restart(batch, f)
    if outbox: restart(lambda: relay(con, phone, f, first_mark), f)
    miss = sum(1 for e in range(1, N + 1) if not phone.got[e]); twice = sum(1 for n in phone.got.values() if n > 1)
    stuck = con.execute("SELECT count(*) FROM outbox WHERE state = 'sending'").fetchone()[0]
    return sum(f.hits.values()), miss, twice, stuck


WAYS = [("先寫庫，再送", dict(write=write_then_send)), ("先送，再寫庫", dict(write=send_then_write)),
        ("outbox", dict(write=write_both, outbox=True)), ("outbox，先記「送出中」再送", dict(write=write_both, outbox=True, first_mark=True)),
        ("outbox＋對方認得編號", dict(write=write_both, outbox=True, dedupe=True))]

if __name__ == "__main__":
    print(f"[{N:,} 筆事件，各一則通知；每個空隙 {P:.0%} 機率當機]"); rows = []
    for name, kw in WAYS:
        c, miss, twice, stuck = run(**kw); rows.append((name, c, miss, twice, stuck))
    table(rows, ["做法", "當機次數", "漏送", "送兩次", "停在「送出中」"], right=(1, 2, 3, 4))
    print("換五個種子的範圍")
    out = []
    for name, kw in WAYS:
        r = [run(**kw, seed=s) for s in range(2, 7)]; out.append((name, *(f"{min(x[i] for x in r)}～{max(x[i] for x in r)}" for i in (1, 2))))
    table(out, ["做法", "漏送", "送兩次"], right=(1, 2))
