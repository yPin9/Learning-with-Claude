"""D12 重演：檔期前多加應用主機，為什麼沒有變快。兩層隊伍：先占一個工作程序，再占一個資料庫位置。
簡化：工作程序在等資料庫時不能做別的事；只算查詢頁；流量用今天的尖峰，不是 2024 年的。"""
import heapq
import random
import sys
from collections import deque

sys.path.insert(0, ".")
from ch01.options import INDEX_FACTOR, PAGE_MS, need, OPTIONS, api, views
from sdlab import case, queueing as q
from sdlab.stats import mean, pct, table

APP_MS, SECONDS = 13, 240                              # 應用程式自己的時間，取自 latency.csv 的平均
OTHER = need(OPTIONS[0], 0, api)                       # API 與寫入平均占掉的資料庫位置，直接從 16 個裡扣掉（簡化）


def two_queues(arrivals, workers, slots, app, db):
    """回傳 (完成時間, 在門外等工作程序, 在門內等資料庫, 總延遲)，每個請求一筆。"""
    events = [(t, i, "arrive") for i, t in enumerate(arrivals)]; heapq.heapify(events)
    door, inside, idle, free = deque(), deque(), workers, slots
    begin, ready, took, out = {}, {}, {}, []
    while events:
        t, i, what = heapq.heappop(events)
        if what == "arrive": door.append(i)
        elif what == "app": ready[i] = t; inside.append(i)
        else: idle += 1; free += 1; out.append((t, begin[i] - arrivals[i], t - ready[i] - took[i], t - arrivals[i]))
        while door and idle: j = door.popleft(); idle -= 1; begin[j] = t; heapq.heappush(events, (t + app(), j, "app"))
        while inside and free: j = inside.popleft(); free -= 1; took[j] = db(); heapq.heappush(events, (t + took[j], j, "db"))
    return out


def run(hosts, factor, rate=views):
    rng = random.Random(case.SEED); a = q.poisson(rate, SECONDS, rng); slots = case.DB_SLOTS - round(OTHER)
    r = two_queues(a, hosts * case.WORKERS_PER_SERVER, slots, q.lognormal(APP_MS / 1000, .35, rng), q.lognormal(PAGE_MS * factor / 1000, .8, rng))
    return sum(x[0] <= SECONDS for x in r) / SECONDS, *(mean([x[k] for x in r]) * 1000 for k in (1, 2)), pct([x[3] for x in r], 95) * 1000


def main():
    print(f"[每一段每秒最多做幾次] 查詢頁尖峰每秒 {views:.0f} 次"); rows = []
    workers, slots = case.APP_SERVERS * case.WORKERS_PER_SERVER, case.DB_SLOTS - round(OTHER)
    for name, n, ms in (("應用程式自己", workers, APP_MS), ("資料庫（現況）", slots, PAGE_MS), ("資料庫（加索引）", slots, PAGE_MS * INDEX_FACTOR)):
        rows.append((name, n, f"{ms:.0f}", f"{n / ms * 1000:,.0f}", f"{views * ms / 1000 / n:.0%}"))
    table(rows, ["資源", "位置", "每次占用 ms", "每秒最多", "占用"], right=range(1, 5))
    for title, f in (("現況", 1), ("加索引", INDEX_FACTOR)):
        rows = []
        for h in (2, 4, 6, 8):
            x, door, inside, p = run(h, f); rows.append((h, f"{x:.0f}", f"{door:,.0f}", f"{inside:,.0f}", f"{p:,.0f}"))
        print(f"[加應用主機] {title}，跑 {SECONDS} 秒"); table(rows, ["應用主機", "每秒完成", "門外等工作程序 ms", "門內等資料庫 ms", "整體 p95 ms"], right=range(5))


if __name__ == "__main__": main()
