"""迷你 deterministic simulation testing（DST）框架，Ch 22 用。

四個零件，全部吃同一個種子化的亂數產生器（PRNG）：
1. 模擬時鐘：sim.now 是整數毫秒，只有事件佇列會推動它，從不讀真實時間。
2. 排程器：一個以 (時間, 同時間的隨機序, 流水號) 排序的 heap；同一毫秒就緒的工作，誰先跑由 PRNG 決定。
3. 模擬網路：每則訊息的延遲由 PRNG 抽（所以會重排），故障期間還會依機率丟包。
4. 協程：節點的程式寫成一般的 async/await，但不是跑在 asyncio 上，而是由本檔的排程器一步一步推。

整個模擬是單執行緒的；只要程式本身不偷讀外部世界（真實時間、os.urandom、set 的迭代順序……），
同一個 seed 就會走出同一條軌跡。
"""

from __future__ import annotations

import copy
import hashlib
import heapq
import random
from collections.abc import Callable, Coroutine
from dataclasses import dataclass
from typing import Any

TIMEOUT = "TIMEOUT"  # rpc 逾時的哨兵值


@dataclass
class Faults:
    drop: float = 0.0  # 故障期間每則訊息被丟掉的機率
    lat_lo: int = 1  # 單程延遲下限（毫秒）
    lat_hi: int = 10  # 單程延遲上限（毫秒）
    until: int = 2_000  # 故障只在 t < until 時注入；之後網路「痊癒」，好讓重試一定收斂


class Future:
    """一個之後才會有值的東西。await 它的協程會被掛起，值到了再由排程器喚醒。"""

    def __init__(self, sim: Sim) -> None:
        self.sim, self.done, self.value = sim, False, None
        self.waiters: list[Task] = []

    def set(self, value: Any) -> None:
        if self.done:  # 逾時之後才到的回覆：直接忽略
            return
        self.done, self.value = True, value
        for t in self.waiters:
            self.sim.ready(t)

    def __await__(self):
        if not self.done:
            yield self  # 交還控制權給排程器，並告訴它「我在等這個」
        return self.value


class Task:
    def __init__(self, sim: Sim, coro: Coroutine[Any, Any, Any], name: str) -> None:
        self.sim, self.coro, self.name = sim, coro, name
        self.result = Future(sim)

    def step(self) -> None:
        try:
            awaited = self.coro.send(None)  # 跑到下一個 await 為止
        except StopIteration as stop:
            self.result.set(stop.value)
            return
        awaited.waiters.append(self)


class Sim:
    def __init__(self, seed: int | random.Random, faults: Faults) -> None:
        self.rng = seed if isinstance(seed, random.Random) else random.Random(seed)
        self.faults = faults
        self.now = 0
        self._q: list[tuple[int, float, int, Callable[[], None]]] = []
        self._seq = 0
        self.nodes: dict[str, Node] = {}
        self.trace: list[str] = []
        self.msg_no = 0  # 第幾則訊息（給 Hypothesis 版指定要丟哪幾則）
        self.drop_set: set[int] | None = None  # 不是 None 時，改用「指定丟哪幾則」取代機率丟包

    # ---- 排程器 ----
    def at(self, delay: int, fn: Callable[[], None]) -> None:
        self._seq += 1
        heapq.heappush(self._q, (self.now + delay, self.rng.random(), self._seq, fn))

    def ready(self, task: Task) -> None:
        self.at(0, task.step)

    def spawn(self, coro: Coroutine[Any, Any, Any], name: str) -> Task:
        t = Task(self, coro, name)
        self.ready(t)
        return t

    def run(self, limit: int = 60_000) -> None:
        while self._q:
            t, _, _, fn = heapq.heappop(self._q)
            if t > limit:
                self.log("SIM", f"time limit {limit} reached")
                return
            self.now = t
            fn()

    # ---- 模擬時鐘 ----
    def sleep(self, ms: int) -> Future:
        f = Future(self)
        self.at(ms, lambda: f.set(None))
        return f

    # ---- 模擬網路 ----
    def send(self, src: str, dst: str, msg: dict[str, Any]) -> None:
        self.msg_no += 1
        n = self.msg_no
        f = self.faults
        if self.drop_set is not None:
            dropped = n in self.drop_set
        else:
            dropped = self.now < f.until and self.rng.random() < f.drop
        if dropped:
            self.log(src, f"-> {dst} {describe(msg)}  #{n} DROPPED")
            return
        lat = self.rng.randint(f.lat_lo, f.lat_hi)
        self.log(src, f"-> {dst} {describe(msg)}  #{n} (+{lat}ms)")
        wire = copy.deepcopy(msg)  # 真的網路會序列化；不讓兩個節點共用同一個 dict
        self.at(lat, lambda: self.nodes[dst].deliver(src, wire))

    # ---- 軌跡 ----
    def log(self, who: str, what: str) -> None:
        self.trace.append(f"t={self.now:5d} {who:>5} {what}")

    def trace_hash(self) -> str:
        return hashlib.sha256("\n".join(self.trace).encode()).hexdigest()[:12]


def describe(msg: dict[str, Any]) -> str:
    keys = ("kind", "op", "id", "ver", "ok", "err")
    return " ".join(f"{k}={msg[k]}" for k in keys if k in msg)


class Node:
    """一台機器：收到 request 就開一個 handler 協程；收到 reply 就喚醒等它的 rpc。"""

    def __init__(self, sim: Sim, name: str) -> None:
        self.sim, self.name = sim, name
        self.pending: dict[str, Future] = {}
        self._rid = 0
        sim.nodes[name] = self

    def deliver(self, src: str, msg: dict[str, Any]) -> None:
        if msg["kind"] == "reply":
            fut = self.pending.get(msg["rid"])
            if fut is not None:
                fut.set(msg)
            return
        self.sim.spawn(self._serve(src, msg), f"{self.name}:{msg['rid']}")

    async def _serve(self, src: str, msg: dict[str, Any]) -> None:
        body = await self.handle(msg)
        self.sim.send(self.name, src, {"kind": "reply", "rid": msg["rid"], **body})

    async def handle(self, msg: dict[str, Any]) -> dict[str, Any]:
        raise NotImplementedError

    async def rpc(self, dst: str, msg: dict[str, Any], timeout: int) -> Any:
        self._rid += 1
        rid = f"{self.name}.{self._rid}"
        fut = Future(self.sim)
        self.pending[rid] = fut
        self.sim.send(self.name, dst, {"kind": "req", "rid": rid, **msg})
        self.sim.at(timeout, lambda: fut.set(TIMEOUT))
        reply = await fut
        del self.pending[rid]
        if reply == TIMEOUT:
            self.sim.log(self.name, f"rpc {rid} to {dst} TIMEOUT")
        return reply


class Lock:
    """協程鎖（模擬 asyncio.Lock）。只鎖得住同一個節點裡的協程。"""

    def __init__(self, sim: Sim) -> None:
        self.sim, self.held = sim, False
        self.queue: list[Future] = []

    async def acquire(self) -> None:
        while self.held:
            f = Future(self.sim)
            self.queue.append(f)
            await f
        self.held = True

    def release(self) -> None:
        self.held = False
        if self.queue:
            self.queue.pop(0).set(None)
