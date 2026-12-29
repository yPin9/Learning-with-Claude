"""跨年開賣的模型：尖峰是二月的兩倍，再加一種故障。從練習 D 的模型長出來，多了付安。

一位買家走三步（選座位 → 填資料 → 付款），三步都成功才算買到；付款那一步先等付安，再確認座位。
數字是假設，用來比較設定，不能預測真的開賣。
"""
import gc
import json
import math
from functools import cache
from pathlib import Path

from srelab.resilience import Bulkhead, RetryBudget
from srelab.sim import Caller, Request, Server, Sim, exp

HERE = Path(__file__).resolve().parent
NOW = json.loads((HERE / "now.json").read_text(encoding="utf-8"))
SEEDS = (3, 14, 25)
BUYERS, MAP, REPORT = 14.0, 13.0, 5.0         # 二月尖峰每秒：新買家、看座位圖、跑報表。14×3＋13＋5＝60
END, THINK, REFUSE = 180, 5.0, 0.01           # 開賣後三分鐘；兩步之間平均想五秒；拒絕一筆花掉一成力氣
FAULT = (30, 120)                             # 故障從第 30 秒到第 120 秒，三種都一樣長
SCENES = {                                    # 三種觸發都發生在兩倍人潮的時候
    "沒有故障": None,
    "座位變慢": dict(slow=4.0),       # INC-25：做事慢四倍
    "少一區": dict(zone=True),        # 兩區剩一半，三區剩三分之二
    "付安卡住": dict(stuck=True),     # INC-03、INC-19：付款呼叫沒有回應
}


class Fuan:
    """付安：平常中位數 0.4 秒；卡住時兩分鐘內都不回答。"""

    def __init__(self, sim):
        self.sim, self.stuck = sim, False

    def submit(self, req, reply):
        wait = 120.0 if self.stuck else self.sim.rng.lognormvariate(math.log(0.4), 0.95)
        self.sim.after(wait, reply, True, "ok")


def workers(s, share=1.0):
    return max(1, int(s["seat_machines"] * 1.25 * share))          # 一台每秒 12.5 筆，每筆 0.1 秒


def run(s, scene, seed, crowd=2.0):
    f, sim, owed = SCENES[scene], Sim(seed), [0]

    def work(rng):
        owed[0], n = 0, owed[0]
        return rng.expovariate(10) + n * REFUSE
    seat = Server(sim, "seat", workers(s), work, queue=s["seat_queue"])
    plain = seat.submit

    def submit(req, reply):
        before = seat.rejected
        plain(req, reply)
        owed[0] += seat.rejected - before
    seat.submit = submit
    if s["shed"]:
        seat.admit = lambda srv, req: len(srv.q) < s["shed"]["pay" if req.klass == "charge" else req.klass]
    budget = lambda: RetryBudget(s["retry_budget"], 20) if s["retry_budget"] else None
    mid = Caller(sim, seat, s["order_timeout"], s["order_tries"] - 1, budget=budget(), propagate=True)
    fuan = Fuan(sim)
    pay = Caller(sim, fuan, s["pay_timeout"], 0, bulkhead=Bulkhead(int(s["pay_slots"])) if s["pay_slots"] else None)

    class Down:                                                     # 付款那一步先問付安，成功才去確認座位
        def call(self, req, reply):
            if req.klass != "charge":
                return mid.call(req, reply)
            pay.call(Request(sim.now), lambda ok, why: mid.call(Request(sim.now, klass="charge"), reply) if ok else reply(False, why))
    order = Server(sim, "order", 200, exp(0.01), queue=1000, downstream=Down())
    edge = Caller(sim, order, s["edge_timeout"], s["edge_tries"] - 1, budget=budget())
    charge = Caller(sim, order, s["pay_timeout"] + s["edge_timeout"], 0)       # 付款不重送
    if f:
        for t, on in zip(FAULT, (True, False)):
            sim.at(t, setattr, seat, "slow", f.get("slow", 1.0) if on else 1.0)
            left = 1 - 1 / s["zones"] if "zone" in f and on else 1.0
            sim.at(t, setattr, seat, "workers", workers(s, left))
            sim.at(t, setattr, fuan, "stuck", bool(f.get("stuck")) and on)
    steps, people, maps = {}, {"came": 0, "picked": 0, "bought": 0}, [0, 0]

    def step(i):
        def done(ok, why):
            row = steps.setdefault(int(sim.now // 60), [0, 0])
            row[0] += ok
            row[1] += 1
            people["picked"] += ok and i == 0
            people["bought"] += ok and i == 2
            if ok and i < 2:
                sim.after(sim.rng.expovariate(1 / THINK), step, i + 1)
        (charge if i == 2 else edge).call(Request(sim.now, klass=("order", "pay", "charge")[i]), done)

    def come(kind, rate):
        if sim.now >= END:
            return
        if kind == "buyer":
            people["came"] += 1
            step(0)
        elif kind == "map":
            maps[1] += 1
            edge.call(Request(sim.now, klass="map"), lambda ok, why: maps.__setitem__(0, maps[0] + ok))
        elif not s["report_off"]:
            edge.call(Request(sim.now, klass="report"), lambda ok, why: None)
        sim.after(sim.rng.expovariate(rate), come, kind, rate)
    come("buyer", BUYERS * crowd)
    come("map", MAP * crowd)
    come("report", REPORT)
    sim.run(END + 40)
    if people["came"] < 100:
        raise ValueError("沒有來客，這一場不能算")
    good, tried = steps.get(END // 60 - 1, (0, 1))                  # 最後一分鐘：故障已經過去，買票的步驟九成以上要成功
    g, n = (sum(r[i] for r in steps.values()) for i in (0, 1))
    return {"bought": people["bought"] / people["came"], "picked": people["picked"] / people["came"],
            "finish": people["bought"] / max(1, people["picked"]), "map": maps[0] / maps[1],
            "step": g / n, "back": good / tried >= 0.9}


def one(job):
    text, scene, seed = job
    gc.disable()                                                    # 短命的小物件很多，跑完再一次回收
    out = run(json.loads(text), scene, seed)
    gc.collect()
    return out
