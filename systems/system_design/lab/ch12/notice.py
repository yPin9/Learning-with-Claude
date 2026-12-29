"""收到通知點進來的人，看到舊狀態的比例。這是最糟的時刻，因為通知是我們發的。
假設：每件三則通知，收到後平均 60 秒點開；其他時間照查詢頁流量。"""
import bisect
import random
import sys

sys.path.insert(0, ".")
from ch11 import traffic
from sdlab import case
from sdlab.stats import table

page = traffic.pages(); up = traffic.updates(page); rng = random.Random(case.SEED)
clicks = [(u[i] + rng.expovariate(1 / 60), k) for k, u in up.items() for i in (1, 6, 7)]
trace = sorted([(t, k, False) for t, k in page] + [(t, k, True) for t, k in clicks])


def run(ttl, invalidate, lost=0.0, seed=1):
    """lost：作廢沒有送到的比例（當機、網路斷）。回傳 (命中率, 點通知看到舊狀態的比例, 件數)。"""
    r = random.Random(seed); missed = {(k, x): r.random() < lost for k, u in up.items() for x in u}; store = {}; hit = old = 0
    for t, k, clicked in trace:
        u = up[k]; at = store.get(k); fresh = at is not None and t - at < ttl
        if fresh and invalidate: fresh = not any(not missed[k, x] for x in u[bisect.bisect_right(u, at):bisect.bisect_right(u, t)])
        if fresh:
            hit += 1; i = bisect.bisect_right(u, t); old += clicked and i > 0 and u[i - 1] > at
        else: store[k] = t
    return hit / len(trace), old / len(clicks)


day = case.PARCELS_PER_MONTH / 30 * 3; rows = []
for name, a in (("TTL 60 秒，不作廢", (60, False)), ("TTL 5 分，不作廢", (300, False)), ("TTL 5 分，寫入時作廢", (300, True)), ("　作廢有 1% 沒送到", (300, True, .01)), ("TTL 24 小時，寫入時作廢", (86_400, True)), ("　作廢有 1% 沒送到", (86_400, True, .01))):
    h, o = run(*a); rows.append((name, f"{h:.0%}", f"{o:.2%}", f"{o * day:,.0f}"))
table(rows, ["做法", "命中率", "點通知卻看到舊狀態", "換成每天幾次"], right=(1, 2, 3))
