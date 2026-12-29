"""快取整個不見的那幾分鐘。情境：查詢頁長到每秒 490 次，靠 TTL 5 分鐘、命中 43% 的快取撐著（Ch 11 的「到時候」）。"""
import sys

sys.path.insert(0, ".")
from ch01.options import API_MS, WRITE_MS, WRITES, api, api_e
from ch11 import traffic
from sdlab import case
from sdlab.queueing import backlog
from sdlab.stats import table

V, PAGE, TTL, EDGE = 490, 36, 300, (10, 30, 60, 120, 300, 600, 1_800)
page = traffic.pages(40_000); seen = [0] * len(EDGE); hits = [0] * len(EDGE); store, wiped = {}, 0.0
for t, k in page:
    if t - wiped >= EDGE[-1]: store, wiped = {}, t - (t - wiped) % EDGE[-1]      # 每半小時把快取清空一次，平均很多次冷啟動
    i = next(i for i, e in enumerate(EDGE) if t - wiped < e); seen[i] += 1
    if k in store and t - store[k] < TTL: hits[i] += 1
    else: store[k] = t
fixed = (api + api_e) * API_MS * .4 + WRITES * WRITE_MS
use = lambda h, v=V: (v * (1 - h) * PAGE + fixed) / 1000 / case.DB_SLOTS
print(f"查詢頁每秒 {V} 次。平常命中 43%：占用 {use(.43):.0%}；完全沒有快取：占用 {use(0):.0%}")
rows, lo = [], 0
for e, s, h in zip(EDGE, seen, hits): rows.append((f"{lo}～{e} 秒", f"{h / s:.0%}", f"{use(h / s):.0%}", f"{s:,}")); lo = e
table(rows, ["快取清空之後", "命中率", "資料庫占用", "樣本"], right=(1, 2, 3))
curve = [hits[next(i for i, e in enumerate(EDGE) if s < e)] / seen[next(i for i, e in enumerate(EDGE) if s < e)] for s in range(1_800)]
for name, v in (("全部放行", lambda s: V), ("前兩分鐘只放行每秒 380 次", lambda s: 380 if s < 120 else V)):
    cap = case.DB_SLOTS * 1000 / PAGE - fixed / PAGE; left = backlog([v(s) * (1 - curve[s]) for s in range(1_800)], cap); m = max(left)
    print(f"[{name}] 資料庫每秒最多做 {cap:.0f} 次；最多積壓 {m:,.0f} 次，要等 {m / cap:.1f} 秒；" + ("半小時內消化完" if not left[-1] else f"半小時後還剩 {left[-1]:,.0f}") + (f"，在第 {max(s for s, x in enumerate(left) if x) + 1} 秒清空" if m and not left[-1] else ""))
