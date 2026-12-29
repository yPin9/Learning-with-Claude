"""現況資料庫的縮小版：用 SQLite 建出包裹、事件、通知與每日統計，固定種子。
SQLite 是單機嵌入式資料庫，可以示範查詢計畫、索引、交易；不能示範 PostgreSQL 的鎖、連線與列級安全。"""
import random
import sqlite3
import time
from datetime import datetime, timedelta

from . import case
from .stats import pct

FLOW = ["created", "picked_up", "at_origin_hub", "line_haul", "at_dest_hub", "loaded", "out_for_delivery", "delivered"]
# API v1 直接把物流商的中文原樣吐出去；同一個狀態有好幾種寫法
V1_TEXT = {"created": ["已建單"], "picked_up": ["已收件", "取件成功"], "at_origin_hub": ["抵達轉運中心", "到站"],
           "line_haul": ["運送中", "轉運中"], "at_dest_hub": ["抵達配送站", "到站"], "loaded": ["裝車"],
           "out_for_delivery": ["配送中", "外出配送"], "delivered": ["已送達", "配達", "簽收"]}
CARRIERS = ["灰雁速遞", "石虎快遞", "藍鯨貨運", "山羌物流", "水獺店到店", "企鵝冷鏈"]

TABLES = """
CREATE TABLE tenants(id INTEGER PRIMARY KEY, name TEXT NOT NULL, plan TEXT NOT NULL);
CREATE TABLE parcels(id INTEGER PRIMARY KEY, tenant_id INTEGER NOT NULL, tracking_no TEXT NOT NULL,
  carrier INTEGER NOT NULL, recipient TEXT NOT NULL, phone TEXT NOT NULL, cod_amount INTEGER NOT NULL, created_at TEXT NOT NULL);
CREATE TABLE events(id INTEGER PRIMARY KEY, parcel_id INTEGER NOT NULL, tenant_id INTEGER NOT NULL,
  status TEXT NOT NULL, occurred_at TEXT NOT NULL, received_at TEXT NOT NULL, location TEXT NOT NULL);
CREATE TABLE notices(id INTEGER PRIMARY KEY, event_id INTEGER NOT NULL, channel TEXT NOT NULL, sent_at TEXT NOT NULL);
CREATE TABLE tenant_daily(tenant_id INTEGER, day TEXT, events INTEGER, delivered INTEGER, PRIMARY KEY(tenant_id, day));
"""
V1_INDEXES = ["CREATE UNIQUE INDEX parcels_tracking ON parcels(tracking_no)",
              "CREATE INDEX events_parcel ON events(parcel_id)",
              "CREATE INDEX events_tenant ON events(tenant_id)"]


def build(parcels=20_000, seed=case.SEED, path=":memory:", indexes=V1_INDEXES, tenants=200):
    """建好並回傳連線。預設 20,000 件、160,000 筆事件，一到兩秒。租戶大小依 1/名次 遞減。"""
    rng = random.Random(seed); con = sqlite3.connect(path); con.executescript(TABLES)
    weights = [1 / k for k in range(1, tenants + 1)]
    con.executemany("INSERT INTO tenants VALUES(?,?,?)",
                    [(i, f"店家{i:04d}", "pro" if i <= 20 else "basic") for i in range(1, tenants + 1)])
    owner = rng.choices(range(1, tenants + 1), weights, k=parcels)
    start = datetime(2026, 12, 5); P, E, N, D = [], [], [], {}
    for p in range(1, parcels + 1):
        t = start + timedelta(seconds=rng.random() * 25 * 86_400); ten = owner[p - 1]
        cod = rng.choice((0, 0, 0, rng.randrange(200, 5000, 10)))
        P.append((p, ten, f"TW{p * 7919 % 10**9:09d}", rng.randrange(6), f"收件人{p}", f"09{p * 104729 % 10**8:08d}", cod, t.isoformat(" ", "seconds")))
        for s in FLOW:
            got = t + timedelta(seconds=rng.expovariate(1 / 900))
            eid = len(E) + 1
            E.append((eid, p, ten, s, t.isoformat(" ", "seconds"), got.isoformat(" ", "seconds"), f"站{rng.randrange(120):03d}"))
            if s in ("picked_up", "out_for_delivery", "delivered"):
                N.append((len(N) + 1, eid, rng.choices(list(case.NOTICE_MIX), case.NOTICE_MIX.values())[0], got.isoformat(" ", "seconds")))
            d = D.setdefault((ten, t.date().isoformat()), [0, 0]); d[0] += 1; d[1] += s == "delivered"
            t += timedelta(seconds=rng.expovariate(1 / 18_000))
    # 事件照「收到的時間」寫入：同一件包裹的 8 筆會散在整張表裡，和正式環境一樣
    E.sort(key=lambda r: r[5]); remap = {r[0]: i for i, r in enumerate(E, 1)}
    con.executemany("INSERT INTO parcels VALUES(?,?,?,?,?,?,?,?)", P)
    con.executemany("INSERT INTO events VALUES(?,?,?,?,?,?,?)", [(i, *r[1:]) for i, r in enumerate(E, 1)])
    con.executemany("INSERT INTO notices VALUES(?,?,?,?)", [(n, remap[e], c, s) for n, e, c, s in N])
    con.executemany("INSERT INTO tenant_daily VALUES(?,?,?,?)", [(*k, *v) for k, v in D.items()])
    for ix in indexes: con.execute(ix)
    con.commit(); con.execute("ANALYZE")
    return con


def plan(con, sql, args=()):
    """查詢計畫，一行一步。SCAN 是整張（或整個索引）掃，SEARCH 是用索引找。"""
    return [r[3] for r in con.execute("EXPLAIN QUERY PLAN " + sql, args)]


def steps(con, sql, args=()):
    """這個查詢用掉的虛擬機指令數（以 100 為單位估）。不受電腦快慢影響，適合貼進教材。"""
    n = 0
    def tick():
        nonlocal n; n += 1; return 0
    con.set_progress_handler(tick, 100)
    try: con.execute(sql, args).fetchall()
    finally: con.set_progress_handler(None, 0)
    return n * 100


def timed(con, sql, args=(), repeat=15):
    """重複執行，回傳中位數毫秒。每台電腦不同，只能比量級。"""
    out = []
    for _ in range(repeat):
        t = time.perf_counter(); con.execute(sql, args).fetchall(); out.append((time.perf_counter() - t) * 1000)
    return pct(out, 50)
