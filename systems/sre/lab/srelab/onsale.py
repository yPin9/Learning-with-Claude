"""INC-25 的縮影：開賣 → 訂單 → 座位三層，重試把 90 秒的變慢變成停不下來的崩潰。

數字是假設，用來重現形狀。所有速率是「每秒幾筆送出訂單」。
"""
import math
from dataclasses import dataclass

from .resilience import Breaker, RetryBudget, TokenBucket
from .sim import Caller, Recorder, Server, Sim, exp, open_loop


@dataclass
class Setup:
    peak: float = 60.0            # 開賣瞬間每秒幾筆
    decay_min: float = 40.0       # 人潮每過這麼多分鐘剩約三分之一
    seat_workers: int = 10        # 座位服務同時處理幾筆
    seat_ms: float = 100.0        # 每筆平均毫秒，所以上限是 10 / 0.1 = 每秒 100 筆
    order_workers: int = 200
    trigger: tuple = (60, 150)    # 座位服務在這段秒數變慢
    slow: float = 4.0             # 變慢幾倍
    edge_timeout: float = 3.0
    edge_retries: int = 2
    seat_timeout: float = 1.0
    seat_retries: int = 2
    base: float = 0.0             # 退避的基準秒數；0 是立刻重試
    budget: bool = False          # 兩層都加重試預算（10%）
    breaker: bool = False         # 訂單 → 座位加斷路器
    seat_queue: int | None = None # 座位服務隊伍上限；None 沒有上限
    drop_expired: bool = False
    limit: float | None = None    # 入口每秒最多放行幾筆
    restarts: tuple = ()          # 在這些秒數重啟座位服務（停 20 秒）
    order_restarts: tuple = ()    # 在這些秒數重啟訂單服務（停 20 秒）
    order_scale: tuple | None = None   # (第幾秒, 訂單服務 worker 變成幾倍)
    relief: tuple = ()            # 候位室：((從第幾秒起, 放行幾成), ...)，照時間排好
    minutes: float = 15.0
    seed: int = 25


def run(s: Setup, bucket=10):
    """回傳 dict：rec（每格統計）、seat（座位服務）、edge／mid（兩層呼叫方）。"""
    sim = Sim(s.seed)
    seat = Server(sim, "seat", s.seat_workers, exp(s.seat_ms / 1000), queue=s.seat_queue, drop_expired=s.drop_expired)
    mk = lambda: RetryBudget(0.1, 20) if s.budget else None
    mid = Caller(sim, seat, s.seat_timeout, s.seat_retries, s.base, budget=mk(),
                 breaker=Breaker(minimum=50, cooldown=5) if s.breaker else None, propagate=True)
    order = Server(sim, "order", s.order_workers, exp(0.01), queue=1000, downstream=mid)
    edge = Caller(sim, order, s.edge_timeout, s.edge_retries, s.base, budget=mk())
    rec, bucket_ = Recorder(sim, bucket), TokenBucket(s.limit, s.limit) if s.limit else None
    end = s.minutes * 60
    sim.at(s.trigger[0], setattr, seat, "slow", s.slow)
    sim.at(s.trigger[1], setattr, seat, "slow", 1.0)
    for t in s.restarts:
        sim.at(t, seat.restart, 20.0)
    for t in s.order_restarts:
        sim.at(t, order.restart, 20.0)
    if s.order_scale:
        sim.at(s.order_scale[0], setattr, order, "workers", int(s.order_workers * s.order_scale[1]))
    hits, load = {}, seat.submit

    def counted(req, reply):
        k = int(sim.now // bucket)
        hits[k] = hits.get(k, 0) + 1
        load(req, reply)
    seat.submit = counted

    def entry(req, reply):
        share = next((x for t, x in reversed(s.relief) if sim.now >= t), 1.0)
        if sim.rng.random() >= share:
            return reply(False, "waiting-room")
        if bucket_ and not bucket_.allow(sim.now):
            return reply(False, "limited")
        edge.call(req, reply)
    open_loop(sim, lambda t: s.peak * math.exp(-t / 60 / s.decay_min), entry, rec, end)
    sim.run(end)
    return {"rec": rec, "seat": seat, "order": order, "edge": edge, "mid": mid, "hits": hits, "sim": sim}


def table(out, bucket=10, every=60):
    """每 every 秒一列：(秒, 每秒送來, 每秒打到座位服務, 成功率)。"""
    rows, end = [], int(out["sim"].now)
    for t in range(0, end, every):
        r = out["rec"].between(t, t + every)
        h = sum(v for k, v in out["hits"].items() if t <= k * bucket < t + every)
        settled = r["good"] + r["bad"]
        rows.append((t, r["offered"] / every, h / every, r["good"] / settled if settled else float("nan")))
    return rows
