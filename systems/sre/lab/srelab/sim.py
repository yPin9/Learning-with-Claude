"""離散事件模擬器：時間是虛擬的，一小時的事故一兩秒跑完，同一個種子結果相同。

Sim      事件佇列與虛擬時鐘
Server   固定數量的 worker＋等候隊伍；做事時可以再呼叫下游（期間 worker 被占住）
Caller   呼叫方：逾時、重試、退避、重試預算、斷路器、隔艙
open_loop / closed_loop   兩種來客方式
Recorder 每個時間格的統計
"""
import heapq
import itertools
import math
import random
from collections import deque

from .resilience import backoff


class Sim:
    def __init__(self, seed=1):
        self.now, self.rng = 0.0, random.Random(seed)
        self._q, self._n = [], itertools.count()

    def at(self, t, fn, *args):
        heapq.heappush(self._q, (max(t, self.now), next(self._n), fn, args))

    def after(self, dt, fn, *args):
        self.at(self.now + dt, fn, *args)

    def run(self, until):
        while self._q and self._q[0][0] <= until:
            self.now, _, fn, args = heapq.heappop(self._q)
            fn(*args)
        self.now = until


class Request:
    __slots__ = ("id", "born", "deadline", "klass")
    _ids = itertools.count(1)

    def __init__(self, born, deadline=float("inf"), klass="normal"):
        self.id, self.born, self.deadline, self.klass = next(Request._ids), born, deadline, klass


def exp(mean):
    """平均 mean 秒的指數分布：偶爾會有特別久的。"""
    return lambda rng: rng.expovariate(1 / mean)


def fixed(sec):
    return lambda rng: sec


class Server:
    """workers 個人同時做事，其餘排隊。queue=None 是沒有上限的隊伍。

    policy        "fifo" 先到先做；"lifo" 後到先做
    drop_expired  True 時，輪到才發現已過期限的請求直接丟掉，不做白工
    admit         函式 (server, req) -> bool，回 False 就在門口拒絕（限流、卸載用）
    downstream    Caller：自己的部分做完後再呼叫下游，等待期間 worker 仍被占住
    """

    def __init__(self, sim, name, workers, service, queue=None, policy="fifo",
                 drop_expired=False, admit=None, downstream=None):
        assert workers > 0 and policy in ("fifo", "lifo")
        self.sim, self.name, self.workers, self.service = sim, name, workers, service
        self.limit, self.policy, self.drop_expired = queue, policy, drop_expired
        self.admit, self.downstream = admit, downstream
        self.q, self.busy, self.slow, self.up = deque(), 0, 1.0, True
        self.arrived = self.rejected = self.expired = self.done = self.wasted = 0
        self.busy_time, self._gen = 0.0, 0

    def submit(self, req, reply):
        """reply(ok, reason) 在處理完成、被拒絕或失敗時呼叫。"""
        self.arrived += 1
        if not self.up:
            return reply(False, "down")
        if self.admit and not self.admit(self, req):
            self.rejected += 1
            return reply(False, "shed")
        if self.busy < self.workers:
            return self._start(req, reply)
        if self.limit is not None and len(self.q) >= self.limit:
            self.rejected += 1
            return reply(False, "full")
        self.q.append((req, reply))

    def _start(self, req, reply):
        self.busy += 1
        dt = self.service(self.sim.rng) * self.slow
        self.busy_time += dt
        self.sim.after(dt, self._own_done, req, reply, self._gen)

    def _own_done(self, req, reply, gen):
        if gen != self._gen:
            return                       # 這個 worker 已經隨重啟消失
        if self.downstream is None:
            return self._finish(req, reply, gen, True, "ok")
        self.downstream.call(req, lambda ok, why: self._finish(req, reply, gen, ok, why))

    def _finish(self, req, reply, gen, ok, why):
        if gen != self._gen:
            return
        self.busy -= 1
        self.done += 1
        if self.sim.now > req.deadline:
            self.wasted += 1             # 做完了，但對方早就不等了
        reply(ok, why)
        while self.q and self.busy < self.workers:
            nxt, rep = self.q.popleft() if self.policy == "fifo" else self.q.pop()
            if self.drop_expired and self.sim.now > nxt.deadline:
                self.expired += 1
                rep(False, "expired")
                continue
            self._start(nxt, rep)

    def restart(self, down_for=0.0):
        """重啟：手上的工作與隊伍全部失敗，down_for 秒後才再接客。"""
        lost, self.q = list(self.q), deque()
        self._gen += 1
        self.busy, self.up = 0, down_for <= 0
        for _, rep in lost:
            rep(False, "restart")
        if down_for > 0:
            self.sim.after(down_for, setattr, self, "up", True)


class Caller:
    """呼叫 target.submit。逾時後放棄等待，但對方不知道，仍會把工作做完。

    retries 是「失敗後最多再試幾次」；budget／breaker／bulkhead 見 resilience.py。
    """

    def __init__(self, sim, target, timeout=None, retries=0, base=0.0, cap=10.0, jitter=True,
                 budget=None, breaker=None, bulkhead=None, propagate=False):
        self.sim, self.target, self.timeout, self.retries = sim, target, timeout, retries
        self.base, self.cap, self.jitter, self.budget = base, cap, jitter, budget
        self.breaker, self.bulkhead, self.propagate = breaker, bulkhead, propagate
        self.calls = self.attempts = self.timeouts = self.fast_fail = 0

    def call(self, req, reply):
        self.calls += 1
        if self.budget:
            self.budget.on_request(self.sim.now)
        self._try(req, reply, 0)

    def _try(self, req, reply, n):
        now = self.sim.now
        if self.breaker and not self.breaker.allow(now):
            self.fast_fail += 1
            return reply(False, "open")
        if self.bulkhead and not self.bulkhead.acquire():
            self.fast_fail += 1
            return reply(False, "bulkhead")
        self.attempts += 1
        state = {"settled": False}
        sub = Request(req.born, min(req.deadline, now + self.timeout) if self.propagate and self.timeout
                      else (now + self.timeout if self.timeout else req.deadline), req.klass)

        def settle(ok, why):
            if state["settled"]:
                return
            state["settled"] = True
            if self.bulkhead:
                self.bulkhead.release()
            if self.breaker:
                self.breaker.record(self.sim.now, ok)
            if ok:
                return reply(True, "ok")
            if n < self.retries and self.sim.now < req.deadline and (
                    self.budget is None or self.budget.allow_retry(self.sim.now)):
                wait = backoff(n, self.base, self.cap, self.sim.rng if self.jitter else None)
                return self.sim.after(wait, self._try, req, reply, n + 1)
            reply(False, why)

        if self.timeout:
            def expire():
                if not state["settled"]:
                    self.timeouts += 1
                    settle(False, "timeout")
            self.sim.after(self.timeout, expire)
        self.target.submit(sub, settle)


class Recorder:
    """每 bucket 秒一格：offered 送來幾個、good 成功、bad 失敗、held 留在候位室、lat 成功的等待秒數。"""

    def __init__(self, sim, bucket=10):
        self.sim, self.bucket, self.rows, self.why = sim, bucket, {}, {}

    def _row(self, t):
        return self.rows.setdefault(int(t // self.bucket), {"offered": 0, "good": 0, "bad": 0, "held": 0, "lat": []})

    def offer(self):
        self._row(self.sim.now)["offered"] += 1

    def result(self, born, ok, why, slow=None):
        lat = self.sim.now - born
        if ok and slow and lat > slow:
            ok, why = False, "slow"
        row = self._row(self.sim.now)
        row["good" if ok else "held" if why == "waiting-room" else "bad"] += 1
        self.why[why] = self.why.get(why, 0) + 1
        if ok:
            row["lat"].append(lat)

    def between(self, a, b):
        rows = [r for k, r in self.rows.items() if a <= k * self.bucket < b]
        return {k: sum(r[k] for r in rows) for k in ("offered", "good", "bad", "held")} | {
            "lat": sorted(x for r in rows for x in r["lat"])}


def open_loop(sim, rate, target, rec, until, patience=None, slow=None, klass=None):
    """開放式來客：不管前面的人做完沒有，照 rate（每秒幾個；數字或 t 的函式）隨機到來。"""
    f = rate if callable(rate) else (lambda t: rate)

    def tick():
        t = sim.now
        if t >= until:
            return
        r = f(t)
        if r > 0:
            req = Request(t, t + patience if patience else float("inf"), klass(sim.rng) if klass else "normal")
            rec.offer()
            target(req, lambda ok, why: rec.result(req.born, ok, why, slow))
        sim.after(sim.rng.expovariate(f(sim.now)) if r > 0 else 1.0, tick)
    tick()


def closed_loop(sim, users, think, target, rec, until, slow=None):
    """封閉式來客：固定 users 個人，等到回覆、想 think 秒，才送下一個。系統越慢，送得越少。"""
    def go():
        if sim.now >= until:
            return
        req = Request(sim.now)
        rec.offer()

        def back(ok, why):
            rec.result(req.born, ok, why, slow)
            sim.after(max(think, 0.001), go)   # 避免立刻被拒時原地打轉
        target(req, back)
    for _ in range(users):
        sim.after(sim.rng.random() * max(think, 0.001), go)


def pct(xs, q):
    """第 q 百分位（最近排名法）；沒有資料回 nan，不回 0，避免把「沒量到」當成很快。"""
    if not xs:
        return float("nan")
    s = sorted(xs)
    return s[max(0, math.ceil(len(s) * q / 100) - 1)]
