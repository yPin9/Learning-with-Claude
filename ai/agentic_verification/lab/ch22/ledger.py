"""Ch 22 的情境：tabsplit 的帳本服務，跑在 sim.py 的模擬世界裡。

  alice 的手機 ─┐            ┌─ w1 ─┐
                ├─(隨機挑)──┤      ├── store（帳本：餘額 + 已套用的 expense id）
  bob 的手機  ──┘            └─ w2 ─┘

- 手機（Client）逐筆送出「記一筆花費」，逾時就換一台 worker 重試，直到收到 ok。
- 兩台 API worker 收到後向 store 讀帳本、用 tabsplit 的 allocate 算分攤、再寫回去。
- worker 有四個版本：
  v1      讀-改-寫，沒有任何並發控制（agent 第一版常見的寫法）
  v1lock  v1 外面包一把協程鎖（看起來修好了，其實只鎖得住同一台 worker）
  v2      改用 compare-and-set（帶版本號的寫入），衝突就重讀重算
  v3      v2 + 用 expense id 做冪等（帳本裡已經有這個 id 就直接回 ok）
"""

from __future__ import annotations

import random
from collections import Counter
from dataclasses import dataclass, field
from typing import Any

from sim import TIMEOUT, Faults, Lock, Node, Sim
from tabsplit.allocate import allocate
from tabsplit.money import Money
from tabsplit.settle import settle

PEOPLE = ["alice", "bob", "carol"]
CLIENT_TIMEOUT = 100  # 手機等 worker 的上限（毫秒）；一筆正常要 6 段訊息 × 最多 10ms = 60ms
STORE_TIMEOUT = 30  # worker 等 store 的上限；正常一來一回最多 2 × 10ms = 20ms
BACKOFF = 20  # 重試前先等一下
MAX_CAS = 20  # CAS 衝突時最多重試幾次
THINK = 1_000  # 兩筆花費之間，使用者在手機上打字的時間：0–1000ms 隨機

QUIET = Faults(drop=0.0, lat_lo=1, lat_hi=10)
LOSSY = Faults(drop=0.05, lat_lo=1, lat_hi=10)


def apply_expense(balances: dict[str, int], e: dict[str, Any]) -> dict[str, int]:
    """付款人 +amount，其他人照權重 -份額（用真正的 tabsplit.allocate）。"""
    shares = allocate(Money(e["amount"], "USD"), e["weights"])
    out = dict(balances)
    out[e["payer"]] += e["amount"]
    for name, s in zip(PEOPLE, shares):
        out[name] -= s.minor
    return out


class Store(Node):
    def __init__(self, sim: Sim) -> None:
        super().__init__(sim, "store")
        self.ver = 0
        self.value: dict[str, Any] = {"balances": {p: 0 for p in PEOPLE}, "applied": []}

    async def handle(self, msg: dict[str, Any]) -> dict[str, Any]:
        if msg["op"] == "get":
            return {"ok": True, "ver": self.ver, "value": self.value}
        if msg["op"] == "cas" and msg["ver"] != self.ver:
            return {"ok": False, "err": "conflict"}
        self.ver += 1  # put，或版本相符的 cas
        self.value = msg["value"]
        return {"ok": True, "ver": self.ver}


class Worker(Node):
    def __init__(self, sim: Sim, name: str, version: str) -> None:
        super().__init__(sim, name)
        self.version = version
        self.lock = Lock(sim)

    async def handle(self, msg: dict[str, Any]) -> dict[str, Any]:
        e = msg["expense"]
        if self.version == "v1":
            return await self.record_v1(e)
        if self.version == "v1lock":
            await self.lock.acquire()
            try:
                return await self.record_v1(e)
            finally:
                self.lock.release()
        return await self.record_cas(e, idempotent=self.version == "v3")

    async def record_v1(self, e: dict[str, Any]) -> dict[str, Any]:
        r = await self.rpc("store", {"op": "get", "id": e["id"]}, STORE_TIMEOUT)
        if r == TIMEOUT:
            return {"ok": False, "err": "store-timeout"}
        v = r["value"]
        new = {"balances": apply_expense(v["balances"], e), "applied": v["applied"] + [e["id"]]}
        w = await self.rpc("store", {"op": "put", "id": e["id"], "value": new}, STORE_TIMEOUT)
        if w == TIMEOUT:
            return {"ok": False, "err": "store-timeout"}
        return {"ok": True}

    async def record_cas(self, e: dict[str, Any], idempotent: bool) -> dict[str, Any]:
        for _ in range(MAX_CAS):
            r = await self.rpc("store", {"op": "get", "id": e["id"]}, STORE_TIMEOUT)
            if r == TIMEOUT:
                return {"ok": False, "err": "store-timeout"}
            v = r["value"]
            if idempotent and e["id"] in v["applied"]:
                return {"ok": True}  # 之前某次嘗試已經寫進去了
            new = {"balances": apply_expense(v["balances"], e), "applied": v["applied"] + [e["id"]]}
            w = await self.rpc("store", {"op": "cas", "id": e["id"], "ver": r["ver"], "value": new}, STORE_TIMEOUT)
            if w == TIMEOUT:
                return {"ok": False, "err": "store-timeout"}
            if w["ok"]:
                return {"ok": True}
        return {"ok": False, "err": "too-many-conflicts"}


class Client(Node):
    def __init__(self, sim: Sim, name: str, expenses: list[dict[str, Any]], workers: list[str], think: int) -> None:
        super().__init__(sim, name)
        self.expenses, self.workers, self.think = expenses, workers, think
        self.acked: list[str] = []

    async def main(self) -> None:
        for e in self.expenses:
            await self.sim.sleep(self.sim.rng.randint(0, self.think))  # 使用者輸入下一筆之前的空檔
            while True:
                w = self.sim.rng.choice(self.workers)  # 負載平衡器隨機挑一台
                r = await self.rpc(w, {"op": "record", "id": e["id"], "expense": e}, CLIENT_TIMEOUT)
                if r != TIMEOUT and r["ok"]:
                    self.acked.append(e["id"])
                    break
                await self.sim.sleep(BACKOFF)


def make_workload(rng: random.Random) -> dict[str, list[dict[str, Any]]]:
    plan: dict[str, list[dict[str, Any]]] = {}
    for payer, per_client in (("alice", 3), ("bob", 2)):  # alice 記三筆、bob 記兩筆
        plan[payer] = [
            {
                "id": f"{payer[0]}{k}",
                "payer": payer,
                "amount": rng.randint(1, 10_000),
                "weights": rng.choice([[1, 1, 1], [1, 1, 0], [2, 1, 1], [0, 1, 1]]),
            }
            for k in range(1, per_client + 1)
        ]
    return plan


@dataclass
class Result:
    violations: list[str]
    sim: Sim
    store: Store
    detail: list[str] = field(default_factory=list)


def check(sim: Sim, store: Store, clients: list[Client], plan: dict[str, list[dict[str, Any]]]) -> tuple[list[str], list[str]]:
    """跑完之後的 oracle。每個違反都帶一個標籤，掃 seed 時才分得出是哪一種 bug。"""
    tags: list[str] = []
    detail: list[str] = []
    every = [e for es in plan.values() for e in es]
    # 活性：故障期過後網路會痊癒，所以每支手機最後都該收到全部的 ok
    if any(len(c.acked) != len(c.expenses) for c in clients):
        tags.append("INCOMPLETE")
    # 安全性 1：每筆花費恰好被套用一次
    count = Counter(store.value["applied"])
    lost = [e["id"] for e in every if count[e["id"]] == 0]
    dup = [f"{i}x{n}" for i, n in sorted(count.items()) if n > 1]
    if lost:
        tags.append("LOST")
        detail.append(f"lost={lost}")
    if dup:
        tags.append("DUP")
        detail.append(f"dup={dup}")
    # 安全性 2：餘額等於「每筆照順序套用一次」的模型（加法可交換，任何順序結果都一樣）
    model = {p: 0 for p in PEOPLE}
    for e in every:
        model = apply_expense(model, e)
    bal = store.value["balances"]
    if bal != model:
        tags.append("MODEL")
        detail.append(f"balances={bal} model={model}")
    # 結算規格（tabsplit/settle.py 的 docstring）：每筆 > 0、轉完歸零
    if sum(bal.values()) == 0:
        transfers = settle(bal)
        if any(t.minor <= 0 for t in transfers):
            tags.append("SETTLE>0")
            detail.append(f"transfers={transfers}")
        after = dict(bal)
        for t in transfers:
            after[t.src] += t.minor
            after[t.dst] -= t.minor
        if any(after.values()):
            tags.append("SETTLE=0")
    return tags, detail


def run(
    seed: int | random.Random,
    version: str,
    faults: Faults,
    *,
    leaky: bool = False,
    think: int = THINK,
    plan: dict[str, list[dict[str, Any]]] | None = None,
    drop_set: set[int] | None = None,
) -> Result:
    sim = Sim(seed, faults)
    sim.drop_set = drop_set
    plan = plan if plan is not None else make_workload(sim.rng)
    store = Store(sim)
    workers = ["w1", "w2"]
    for w in workers:
        Worker(sim, w, version)
    clients = [Client(sim, f"ph{payer[0].upper()}", es, workers, think) for payer, es in plan.items()]
    # leaky=True 示範決定性外洩：用 set 決定啟動順序。set 的迭代順序取決於字串雜湊，
    # 而 Python 每個行程的字串雜湊種子（PYTHONHASHSEED）預設是隨機的。
    order = [c for n in {c.name for c in clients} for c in clients if c.name == n] if leaky else clients
    for c in order:
        sim.spawn(c.main(), c.name)
    sim.run()
    tags, detail = check(sim, store, clients, plan)
    return Result(tags, sim, store, detail)
