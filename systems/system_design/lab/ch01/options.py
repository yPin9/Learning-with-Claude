"""查詢頁在檔期尖峰變慢，五個選項。先算位置夠不夠，再模擬，再把大象購物加進來。
簡化：一次頁面＝在資料庫占一個位置，連續跑三條查詢；報表與後台沒有算進來。"""
import random
import sys

sys.path.insert(0, ".")
from sdlab import cachesim, case, costs, queueing as q
from sdlab.stats import pct, table

PAGE_MS, API_MS, WRITE_MS = 90, 60, case.IMPORT_DB_MS       # 現況每次在資料庫裡的時間：3 條 × 30 ms、2 條 × 30 ms
INDEX_FACTOR = .4                                           # 文彬的猜測：涵蓋索引讓查詢時間剩四成。還沒量過
WAITING_ROOM = 200                                          # 反向代理最多讓幾個請求排隊，超過就回 503
WRITES = case.importer_rate()

views = case.per_second(case.VIEWS_PER_PARCEL)[1]
api = case.PARCELS_PER_MONTH / case.DAYS * case.API_CALLS_PER_PARCEL * case.PEAK_DAY / 86_400
e = case.ELEPHANT
views_e = case.per_second(case.VIEWS_PER_PARCEL, e["parcels_per_month"], e["peak_day"])[1]
api_e = e["parcels_per_month"] / case.DAYS * case.API_CALLS_PER_PARCEL * e["peak_day"] / 86_400
hit = cachesim.simulate(cachesim.tracking_views(20_000, random.Random(case.SEED)), None, ttl=60).hit_ratio


def option(name, page=PAGE_MS, api_ms=API_MS, slots=case.DB_SLOTS, pass_through=1.0): return name, page, api_ms, slots, pass_through


OPTIONS = [option("A 什麼都不做"), option("B 加涵蓋索引", PAGE_MS * INDEX_FACTOR, API_MS * INDEX_FACTOR),
           option("C 快取 60 秒", pass_through=1 - hit), option("D 資料庫加倍", slots=case.DB_SLOTS * 2)]


def need(o, v, a): _, page, api_ms, _, thru = o; return (v * thru * page + a * api_ms + WRITES * WRITE_MS) / 1000


def simulate(o, v, a, seconds=240, seed=case.SEED):
    """回傳查詢頁的 (p95 毫秒, 被拒比例)。被快取擋下的請求不進資料庫，算 2 毫秒。"""
    _, page, api_ms, slots, thru = o; rng = random.Random(seed)
    kinds, rates = ["page", "api", "write"], [v * thru, a, WRITES]
    ms = {"page": page, "api": api_ms, "write": WRITE_MS}
    pick = rng.choices(kinds, rates, k=int(sum(rates) * seconds * 1.2) + 10); it = iter(pick)
    r = q.simulate(q.poisson(sum(rates), seconds, rng), lambda: q.lognormal(ms[next(it)] / 1000, .8, rng)(), slots, WAITING_ROOM)
    served = [x * 1000 for x, k in zip(r.latencies, pick) if k == "page"]     # service() 只在被接受時呼叫，順序對得上
    cached = [2.0] * round(len(served) * (1 - thru) / thru)
    return pct(served + cached, 95), r.rejected / (r.rejected + len(r.latencies))


def main():
    print(f"檔期尖峰：查詢頁每秒 {views:.0f} 次、API {api:.0f} 次、寫入 {WRITES:.0f} 筆；資料庫 {case.DB_SLOTS} 個位置")
    print(f"快取 60 秒的命中率（合成的查詢頁流量）：{hit:.0%}")
    for title, v, a in (("[現在]", views, api), ("[加上大象，兩邊尖峰重疊]", views + views_e, api + api_e)):
        rows = []
        for o in OPTIONS:
            n = need(o, v, a); p, rej = simulate(o, v, a)
            rows.append((o[0], f"{n:.1f}", o[3], f"{n / o[3]:.0%}", f"{p:,.0f} ms", f"{rej:.0%}"))
        print(title); table(rows, ["選項", "需要", "有", "占用", "p95", "被拒"], right=range(1, 6))
    extra = costs.price("db.32vcpu") - costs.price("db.16vcpu")
    print(f"D 的月費：多 NT${extra:,.0f}（只算主庫）；快取一台 NT${costs.price('cache.8gb'):,.0f}")


if __name__ == "__main__": main()
