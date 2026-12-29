"""一邊翻頁，資料一邊改。頁碼版與三種游標各漏幾筆、重幾筆；深頁的代價用 SQLite 步數量。"""
import random
import sqlite3
import sys

sys.path.insert(0, ".")
from collections import Counter

from sdlab import case, db
from sdlab.stats import mean, table

SIZE = 100


def walk(fetch, change):
    """翻到沒有為止；每翻一頁，世界就往前走一步。回傳拿到的 id（含重複）。"""
    got, token = [], None
    while True:
        rows, token = fetch(token)
        got += [r[0] for r in rows]
        if token is None: return got
        change()


def fresh(n, seed):
    """n 件還沒送達的包裹；建立時間只到秒，所以有同一秒的。"""
    rng = random.Random(seed); con = sqlite3.connect(":memory:")
    con.execute("CREATE TABLE p(id INTEGER PRIMARY KEY, at INTEGER, done INTEGER)")
    con.executemany("INSERT INTO p VALUES(?,?,0)", [(i, t) for i, t in enumerate(sorted(rng.randrange(n // 3) for _ in range(n)), 1)])
    return con, rng


def by_page(con, order, where="1"):
    def fetch(k):
        k = k or 0; r = con.execute(f"SELECT id FROM p WHERE {where} ORDER BY {order} LIMIT ? OFFSET ?", (SIZE, k * SIZE)).fetchall()
        return r, (k + 1 if len(r) == SIZE else None)
    return fetch


def by_cursor(con, where="1", tie=True, desc=False):
    op, d = ("<", "DESC") if desc else (">", "ASC")
    def fetch(c):
        c = c or ((1 << 60, 1 << 60) if desc else (-1, -1))
        cond, args = (f"(at, id) {op} (?, ?)", c) if tie else (f"at {op} ?", c[:1])
        r = con.execute(f"SELECT id, at FROM p WHERE {where} AND {cond} ORDER BY at {d}, id {d} LIMIT ?", (*args, SIZE)).fetchall()
        return r, ((r[-1][1], r[-1][0]) if len(r) == SIZE else None)
    return fetch


def trial(kind, seed, n=5_000):
    con, rng = fresh(n, seed); top = [n]
    def arrive():                                   # 每翻一頁，多出 12 件新的
        for _ in range(12):
            top[0] += 1; con.execute("INSERT INTO p VALUES(?,?,0)", (top[0], n))
    def deliver():                                  # 每翻一頁，隨機 12 件送達，從「在途」清單消失
        con.executemany("UPDATE p SET done=1 WHERE id=?", [(rng.randrange(1, n + 1),) for _ in range(12)])
    start = set(range(1, n + 1))
    if kind == "頁碼，新的排前面": got = walk(by_page(con, "at DESC, id DESC"), arrive)
    if kind == "游標，新的排前面": got = walk(by_cursor(con, desc=True), arrive)
    if kind == "頁碼，只看在途": got = walk(by_page(con, "at, id", "done=0"), deliver)
    if kind == "游標，只看在途": got = walk(by_cursor(con, "done=0"), deliver)
    if kind == "游標只記時間，沒記編號": got = walk(by_cursor(con, tie=False), lambda: None)
    still = {i for i, in con.execute("SELECT id FROM p WHERE done=0")} & start     # 從頭到尾都該在清單上的
    seen = Counter(got)
    return len(still - set(seen)), sum(c - 1 for c in seen.values())


def main():
    print("[5,000 件，每頁 100，每翻一頁資料動 12 件；20 個種子的平均（最少～最多）]")
    rows = []
    for k in ("頁碼，新的排前面", "游標，新的排前面", "頁碼，只看在途", "游標，只看在途", "游標只記時間，沒記編號"):
        t = [trial(k, s) for s in range(20)]; f = lambda x: f"{mean(x):.0f}（{min(x)}～{max(x)}）"
        rows.append((k, f([a for a, _ in t]), f([b for _, b in t])))
    table(rows, ["翻法", "漏掉", "重複"], right=(1, 2))
    con = db.build(); con.execute("CREATE INDEX feed ON events(tenant_id, id)")
    q = "SELECT id, parcel_id, status FROM events WHERE tenant_id=1 AND {} ORDER BY id LIMIT 100 {}"
    ids = [i for i, in con.execute("SELECT id FROM events WHERE tenant_id=1 ORDER BY id")]
    print(f"[翻得越深越貴嗎] 最大租戶 {len(ids):,} 筆事件，SQLite 步數")
    table([(f"第 {p} 頁", f"{db.steps(con, q.format('1', f'OFFSET {(p - 1) * 100}')):,}",
            f"{db.steps(con, q.format('id > ?', ''), (ids[(p - 1) * 100 - 1] if p > 1 else 0,)):,}") for p in (1, 10, 100, 250)],
          ["", "頁碼", "游標"], right=(1, 2))


if __name__ == "__main__": main()
