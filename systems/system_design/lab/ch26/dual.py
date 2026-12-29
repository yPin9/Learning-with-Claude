"""兩個資料庫，一直有人在改。四種「讓兩邊一樣」的做法，跑同一串改動，最後逐筆比。
兩邊各是一個 SQLite：各自有交易，彼此沒有共同的交易。"""
import random
import sqlite3
import sys

sys.path.insert(0, ".")
from sdlab import case
from sdlab.faults import Crash, Faults, until_done
from sdlab.stats import table

KEYS, OPS, P = 2_000, 10_000, .005


def ops(seed):
    """(第幾次, 動作, 包裹)。九成五是改值，半成是刪除；刪掉的可能之後又出現。"""
    rng = random.Random(seed)
    return [(i, "刪" if rng.random() < .05 else "寫", rng.randrange(KEYS)) for i in range(1, OPS + 1)]


def store():
    con = sqlite3.connect(":memory:", isolation_level=None)
    con.executescript("CREATE TABLE p(id INTEGER PRIMARY KEY, v INTEGER); CREATE TABLE outbox(i INTEGER PRIMARY KEY, op TEXT, k INTEGER);")
    return con


def put(con, i, op, k):
    if op == "刪": con.execute("DELETE FROM p WHERE id = ?", (k,))
    else: con.execute("INSERT INTO p VALUES(?,?) ON CONFLICT(id) DO UPDATE SET v = excluded.v", (k, i))


def naive(old, new, todo, f, rng):
    for o in todo:
        put(old, *o)
        try: f.at("中間")
        except Crash: continue                      # 程序死了；重啟後從下一個請求接起，沒有人知道 new 少一次
        put(new, *o)


def two_workers(old, new, todo, f, rng):
    """沒有當機。兩個工作者各做一次改動，寫 old 的先後和寫 new 的先後可能相反。"""
    for a, b in zip(todo[::2], todo[1::2]):
        b = (b[0], b[1], a[2]) if rng.random() < .02 else b          # 2%：兩個人剛好同時改同一件
        for o in (a, b): put(old, *o)
        for o in ((b, a) if rng.random() < .5 else (a, b)): put(new, *o)


def polling(old, new, todo, f, rng):
    """只寫 old；每 100 次改動，把「上次之後改過的」抄過去。刪掉的列查不到，所以抄不到。"""
    for n in range(0, len(todo), 100):
        for o in todo[n:n + 100]: put(old, *o)
        for k, v in old.execute("SELECT id, v FROM p WHERE v > ?", (n,)).fetchall(): put(new, v, "寫", k)


def outbox(old, new, todo, f, rng):
    """改動和待搬清單同一筆交易；搬運工照順序套用，做完才劃掉。哪裡當掉都從清單接。"""
    for o in todo: old.execute("BEGIN"); put(old, *o); old.execute("INSERT INTO outbox VALUES(?,?,?)", o); old.execute("COMMIT")
    def relay():
        while r := old.execute("SELECT * FROM outbox ORDER BY i LIMIT 1").fetchone():
            put(new, *r); f.at("中間"); old.execute("DELETE FROM outbox WHERE i = ?", r[:1])
    until_done(relay, 10_000)


def diff(old, new):
    a, b = (dict(c.execute("SELECT * FROM p")) for c in (old, new))
    return len(a.keys() - b.keys()), len(b.keys() - a.keys()), sum(a[k] != b[k] for k in a.keys() & b.keys())


def main():
    rows, crashes = [], {}
    for name, way in (("寫完舊的再寫新的，偶爾當掉", naive), ("同上，沒有當機，兩個工作者", two_workers), ("只寫舊的，定時抄改過的", polling), ("改動＋清單同一筆交易，再搬", outbox)):
        runs = []
        for s in range(5):
            old, new = store(), store(); f = Faults(seed=s, 中間=P); way(old, new, ops(case.SEED + s), f, random.Random(s)); runs.append(diff(old, new)); crashes.setdefault(way, f.hits['中間'])
        lo, hi = min(map(sum, runs)), max(map(sum, runs)); rows.append((name, *runs[0], f"{lo}～{hi}"))
        assert (hi == 0) == (way is outbox)
    print(f"[{KEYS:,} 件包裹、{OPS:,} 次改動，做完逐筆比] 當掉的機率是每次 {P:.1%}")
    table(rows, ["做法", "新的少了", "新的多了", "值不同", "五個種子合計"], right=(1, 2, 3, 4))
    print(f"[第一個種子當掉幾次] 第一種 {crashes[naive]} 次，第四種 {crashes[outbox]} 次")


if __name__ == "__main__": main()
