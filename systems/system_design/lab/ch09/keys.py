"""主鍵：遞增整數、UUIDv4、UUIDv7。看表多大，以及最新的 1,000 筆落在幾頁。"""
import random
import sqlite3
import sys
import uuid

sys.path.insert(0, ".")
from ch09.pages import size
from sdlab.stats import table

N, LAST = 100_000, 1_000


def uuid7(ms, rng):
    """RFC 9562：前 48 位元是毫秒時間，接版本 7，其餘隨機。同一毫秒內不保證順序。"""
    v = ms << 80 | 7 << 76 | rng.getrandbits(12) << 64 | 0b10 << 62 | rng.getrandbits(62)
    return uuid.UUID(int=v).bytes


def run(kind, seed=1):
    rng = random.Random(seed); ms = 1_798_000_000_000; keys = []
    for i in range(N):
        ms += round(rng.expovariate(1 / 50))                # 平均每 50 毫秒一筆，約等於平日的事件量
        keys.append({"遞增整數": lambda: i + 1, "UUIDv4": lambda: uuid.UUID(int=rng.getrandbits(128), version=4).bytes, "UUIDv7": lambda: uuid7(ms, rng)}[kind]())
    con = sqlite3.connect(":memory:")
    con.execute(f"CREATE TABLE t(k {'INTEGER' if kind == '遞增整數' else 'BLOB'} PRIMARY KEY, body BLOB) WITHOUT ROWID")
    con.executemany("INSERT INTO t VALUES(?, zeroblob(100))", ((k,) for k in keys))
    ends = []; total = 0
    for (c,) in con.execute("SELECT ncell FROM dbstat WHERE name='t' AND pagetype='leaf' ORDER BY path"): total += c + 1; ends.append(total)
    import bisect
    recent = set(keys[-LAST:]); pages = {bisect.bisect_left(ends, i) for i, (k,) in enumerate(con.execute("SELECT k FROM t ORDER BY k"), 1) if k in recent}
    back = sum(b < a for a, b in zip(keys, keys[1:]))
    n, b = size(con, "t"); return kind, f"{n:,}", f"{b / N:.0f}", len(pages), f"{back:,}"


table([run(k) for k in ("遞增整數", "UUIDv4", "UUIDv7")], ["主鍵", "頁數", "每列位元組", f"最新 {LAST:,} 筆落在幾頁", "比前一筆小的次數"], right=(1, 2, 3, 4))
assert uuid.UUID(bytes=uuid7(1_798_000_000_000, random.Random(1))).version == 7
