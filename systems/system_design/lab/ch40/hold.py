"""保留幾分鐘？1,000 張票，每秒放 2 個人進來，每人保留一張，付款或超時。
假設：三成的人不付錢就離開；其餘的付款時間是對數常態，中位數 3 分鐘。簡化：一人一張、不選位、付款一定成功、不再回來。"""
import heapq
import math
import random
import sqlite3
import sys

sys.path.insert(0, ".")
from sdlab.case import SEED
from sdlab.stats import table

TICKETS, PER_SECOND, LEAVE, MEDIAN, SIGMA = 1_000, 2.0, .30, 180, .6


def run(minutes, check=True, seed=SEED, rate=PER_SECOND):
    """回傳 dict：賣完花幾分鐘、付了錢但票已經給別人或過期、一張賣兩次、進來卻沒票的人。"""
    con = sqlite3.connect(":memory:"); con.execute("CREATE TABLE t(id INTEGER PRIMARY KEY, state TEXT DEFAULT 'free', who INT, until REAL)")
    con.executemany("INSERT INTO t(id) VALUES (?)", ((i,) for i in range(TICKETS))); con.execute("CREATE INDEX i ON t(state, until)")
    rng, hold = random.Random(seed), minutes * 60; events, n = [(0.0, 0, "enter", 0)], 0
    out = dict(sold=0, late=0, twice=0, empty=0, done=None)
    while events and out["done"] is None:
        now, _, kind, who = heapq.heappop(events)
        if kind == "enter":
            n += 1; heapq.heappush(events, (now + rng.expovariate(rate), n, "enter", n))
            pays = None if rng.random() < LEAVE else rng.lognormvariate(math.log(MEDIAN), SIGMA)
            free = con.execute("SELECT id FROM t WHERE state='free' LIMIT 1").fetchone() or con.execute("SELECT id FROM t WHERE state='held' AND until <= ? LIMIT 1", (now,)).fetchone()
            if not free: out["empty"] += 1; continue
            con.execute("UPDATE t SET state='held', who=?, until=? WHERE id=?", (who, now + hold, free[0]))
            if pays is not None: heapq.heappush(events, (now + pays, who, f"pay{free[0]}", who))
        else:
            seat = int(kind[3:])
            if con.execute("UPDATE t SET state='sold' WHERE id=? AND who=? AND state='held' AND until > ?", (seat, who, now)).rowcount: out["sold"] += 1
            elif check: out["late"] += 1
            else:                                   # 付了錢就給票，不看票還是不是這個人的
                owner, state = con.execute("SELECT who, state FROM t WHERE id=?", (seat,)).fetchone()
                if owner == who and state == "held": con.execute("UPDATE t SET state='sold' WHERE id=?", (seat,)); out["sold"] += 1
                else: out["twice"] += 1
            if out["sold"] == TICKETS: out["done"] = now / 60
        if now > 6 * 3600: break
    return out


def span(xs): return f"{min(xs):,.0f}～{max(xs):,.0f}" if round(min(xs)) != round(max(xs)) else f"{xs[0]:,.0f}"


if __name__ == "__main__":
    rows = []
    for m in (2, 5, 10, 15, 30):
        A, B = [run(m, seed=s) for s in range(1, 6)], [run(m, check=False, seed=s) for s in range(1, 6)]
        rows.append((f"{m} 分", span([a["done"] for a in A]), span([a["late"] for a in A]), span([b["twice"] for b in B]), span([a["empty"] for a in A])))
    print("五個種子的最小～最大"); table(rows, ["保留", "幾分鐘全部賣完", "付了錢但票沒了", "付款時不檢查：一票兩賣", "進來時看到沒票"], right=(1, 2, 3, 4))
