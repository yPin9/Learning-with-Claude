"""把 design.json 換成數字：占用、延遲、落後幾分鐘、快取有多舊、月費。數字與假設都沿用前面的章節，一處都不另訂：
Ch 1 的 90／60 毫秒與「索引剩四成」（還沒量過）、Ch 7 的件數、Ch 13 的流量與每則 12 毫秒、Ch 15 的那一列、Ch 17 的成長。
本練習自己的假設只有三個，寫在下面。沒有算進來：報表、後台、每家店的額度（Ch 16）、供應商限流、VACUUM。"""
import contextlib
import io
import random
import sys
from functools import lru_cache

sys.path.insert(0, ".")
from ch01.options import API_MS, INDEX_FACTOR, PAGE_MS, WAITING_ROOM
from ch13 import split as ch13
from ch06 import burst
from ch17 import lifecycle
from ch18.gap import missed, writes
from sdlab import case, costs, queueing as q
from sdlab.stats import pct

EXTRA_INDEX = .15                                 # events 每多一個索引，寫一筆多 15%（Ch 9：41 → 47 步）
QUEUE_MS = {"db_table": 6, "managed": 3, "none": 0}   # 每則待辦在主庫花幾毫秒；6 是 Ch 13 三個假設的中間值
COMMIT_MS = 3                                     # 統計放到交易最後時，還要握著那一列多久（Ch 15 的提交時間）
E, SLOTS = case.ELEPHANT, {16: "db.16vcpu", 32: "db.32vcpu"}
MEMORY = {16: 64, 32: 128}                        # GB，見 prices.csv
YEARLY_DAYS = {"db_table": 4, "managed": 8, "none": 0, "cache": 12}      # 維運人日：Ch 31、Ch 11
OWN_DB = 444_000                                  # 大象自己一套資料庫，每月多付（Ch 16）


def peak(per_parcel, day_ratio, own_db):
    """最忙一小時每秒幾次：(平日, 自己的檔期, 加上大象的檔期)。大象有自己的資料庫時，不算在主庫。"""
    ours = case.per_second(per_parcel, peak_day=day_ratio)[1]
    return ours, 0 if own_db else case.per_second(per_parcel, E["parcels_per_month"], E["peak_day"])[1]


SCENES = {"平日": (1, False), "檔期，現在的客戶": (case.PEAK_DAY, False), "檔期，加上大象": (case.PEAK_DAY, True)}


def write_ms(facts): return case.IMPORT_DB_MS * (1 + EXTRA_INDEX * max(0, facts["index_weight"] - 2))


def rates(scene, d, facts, hit, factor):
    """{工作: (每秒幾次, 每次幾毫秒)}"""
    day, both = SCENES[scene]; f = factor if facts["covered"] else 1.0
    def per_s(n): a, b = peak(n, day, d["isolation"]["elephant"] == "own_db"); return a + (b if both else 0)
    api = (case.PARCELS_PER_MONTH * day + (E["parcels_per_month"] * E["peak_day"] if both and d["isolation"]["elephant"] != "own_db" else 0)) / case.DAYS * case.API_CALLS_PER_PARCEL / 86_400
    notices = QUEUE_MS[d["queue"]["kind"]]; write = per_s(case.EVENTS_PER_PARCEL)
    if not notices: write = min(write, ch13.SYNC)                # 同步送通知時，匯入器自己就擋住了寫入（Ch 1、Ch 7）
    return {"page": (per_s(case.VIEWS_PER_PARCEL) * (1 - hit), PAGE_MS * f), "api": (api, API_MS * f), "write": (write, write_ms(facts)),
            **({"job": (per_s(case.NOTICES_PER_PARCEL), notices)} if notices else {})}


def slots(work): return sum(r * ms for r, ms in work.values()) / 1000


@lru_cache(maxsize=None)
def pages(work, have, hit, seconds=120, seed=case.SEED):
    """模擬最忙的兩分鐘。回傳查詢頁的 (p95 毫秒, 被拒比例)；快取擋下的算 2 毫秒。做法同 Ch 1。"""
    rng = random.Random(seed); ms = {k: m for k, _, m in work}; total = sum(r for _, r, _ in work)
    pick = rng.choices([k for k, _, _ in work], [r for _, r, _ in work], k=int(total * seconds * 1.2) + 10); it = iter(pick)
    r = q.simulate(q.poisson(total, seconds, rng), lambda: q.lognormal(ms[next(it)] / 1000, .8, rng)(), have, WAITING_ROOM)
    served = [x * 1000 for x, k in zip(r.latencies, pick) if k == "page"]
    return pct(served + [2.0] * round(len(served) * hit / (1 - hit)), 95), r.rejected / (r.rejected + len(r.latencies))


def row_cap(d, facts):
    """「每天每店一列」把整個匯入封在每秒幾筆。每晚重算就沒有這一列。"""
    s = d["stats"]
    if s["mode"] == "nightly": return float("inf")
    ours, theirs = peak(case.EVENTS_PER_PARCEL, case.PEAK_DAY, False); share = theirs / (ours + theirs)
    return 1000 / (COMMIT_MS if s["update_last"] else write_ms(facts)) / share * s["buckets"]


@lru_cache(maxsize=None)
def lags(importers, senders, per_worker, cap, sync):
    """三種流量下的 (狀態最多晚幾分, 通知最多晚幾分)。流量同 Ch 13：平日、INC-10 那一週、2027-06-18 的壞情況。"""
    flat = [case.PARCELS_PER_MONTH / case.DAYS * case.EVENTS_PER_PARCEL * h for _ in range(3) for h in case.HOURLY]; out = {}
    for name, hourly in zip(SCENES, (flat, [int(r["events"]) for r in burst.november()], ch13.june())):
        flow = ch13.minutes(hourly); speed = ch13.SYNC if sync else min(importers * per_worker, cap)
        done, a = ch13.stage(flow, lambda i: speed)
        if sync: out[name] = max(a), max(a); continue
        _, b = ch13.stage([x * ch13.PER_EVENT for x in done], lambda i: ch13.SEND * senders); out[name] = max(a), ch13.end_to_end(a, b)
    return out


@lru_cache(maxsize=None)
def stale(ttl, purge):
    """(命中率, 每天幾個人點開通知卻看到舊狀態)。用 Ch 12 的流量：有人會因為收到通知才回來看。"""
    if not ttl: return 0.0, 0.0
    with contextlib.redirect_stdout(io.StringIO()): from ch12 import notice      # 那支腳本一匯入就會印表
    h, old = notice.run(ttl, purge); return h, old * notice.day


@lru_cache(maxsize=None)
def feed_gap(workers, delay): return missed(writes(workers, random.Random(case.SEED)), delay)


def kept(months, later=12):
    """一年後手上有幾件：現有客戶照原來的直線成長，大象從 2027-04 起每月 300 萬件。"""
    grow = lifecycle.BY_MONTH + [case.MONTH_NOW + lifecycle.STEP * i for i in range(1, later + 1)]
    return sum(grow[-months:]) + E["parcels_per_month"] * min(months, later - 3)


def gb(parcels, raw): return parcels * case.EVENTS_PER_PARCEL * (case.ROW_BYTES + case.INDEX_BYTES - (0 if raw else lifecycle.RAW)) / 1e9


def bill(d, facts):
    """{項目: 每月 NT$}，2028-01 的量。只列會因為這份設計而不同的項目；應用主機、流量、日誌、通知費不在內。"""
    P = costs.price; ev, raw, per = d["events"], d["raw"], d["personal"]; n = kept(ev["keep_months"] or 999)
    raw_gb = kept(raw["keep_months"] or 999) * case.EVENTS_PER_PARCEL * lifecycle.RAW / 1e9
    out = {"資料庫主機兩台": 2 * P(SLOTS[d["db_slots"]]), "資料庫儲存": gb(n, facts["raw_in_row"]) * P("db.storage")}
    out["原始訊息"] = {"object_storage": raw_gb * P("object.standard"), "db_table": raw_gb * P("db.storage"), "event_row": 0}[raw["where"]]
    out["簽收照片"] = kept(round(per["photo_days"] / 30) if per["photo_days"] else 999) * case.PHOTO_KB / 1e6 * P("object.standard")
    million = (case.PARCELS_PER_MONTH + E["parcels_per_month"]) * case.NOTICES_PER_PARCEL / 1e6
    out["佇列"] = (million * P("queue") if d["queue"]["kind"] == "managed" else 0) + YEARLY_DAYS[d["queue"]["kind"]] * case.PERSON_DAY / 12
    out["共用快取"] = P("cache.8gb") + YEARLY_DAYS["cache"] * case.PERSON_DAY / 12 if d["cache"]["page_ttl_s"] else 0
    out["大象自己的資料庫"] = OWN_DB if d["isolation"]["elephant"] == "own_db" else 0
    return out


def hot_gb(d, facts):
    """最近 30 天的事件連索引，放不放得進記憶體。"""
    return gb(case.PARCELS_PER_MONTH + (0 if d["isolation"]["elephant"] == "own_db" else E["parcels_per_month"]), facts["raw_in_row"])
