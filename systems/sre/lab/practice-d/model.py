"""開賣的模型：買票的人 → 入口 → 訂單服務 → 座位服務，加上看座位圖和跑報表的人。

一位買家要走三步（選座位 → 填資料 → 付款），每一步都打一次座位服務。三步都成功才算買到。
拒絕也要花力氣：每拒絕一筆，座位服務少做 REFUSE 秒的事（Ch 25）。
數字是假設，用來比較設定，不能拿來預測真的開賣。
"""
import math
from collections import deque

from srelab.resilience import Breaker, RetryBudget
from srelab.sim import Caller, Request, Server, Sim, exp, pct

BUYERS, MAP, REPORT = 14.0, 13.0, 5.0        # 尖峰每秒幾位新買家、幾次看座位圖、幾次報表；合計打座位服務 14×3＋13＋5＝60
END, THINK, REFUSE = 240, 5.0, 0.01           # 開賣後四分鐘；兩步之間平均想五秒；拒絕一筆花掉正常工作的一成
SCENES = {                                    # 人潮幾倍、從幾秒到幾秒、座位服務變慢幾倍、剩幾成 worker
    "順利": dict(crowd=1.0, fault=None),
    "變慢": dict(crowd=1.0, fault=(30, 120, 4.0, 1.0)),     # INC-25：排程讓座位服務慢 90 秒
    "少一區": dict(crowd=1.0, fault=(30, 180, 1.0, 0.5)),   # Ch 27：少一個可用區，兩分半後回來
    "人潮三倍": dict(crowd=3.0, fault=None),                 # 開賣名單上的預期規模填錯了
}


def run(s, scene, seed):
    """s 是設定（now.json 的格式）。回傳一場開賣的結果。"""
    c, sim = SCENES[scene], Sim(seed)
    owed = [0]                                                      # owed：已經拒絕、還沒算力氣的筆數

    def work(rng):
        owed[0], n = 0, owed[0]
        return rng.expovariate(10) + n * REFUSE
    seat = Server(sim, "seat", workers(s), work, queue=s["seat_queue"], drop_expired=s["drop_expired"])
    plain = seat.submit

    def submit(req, reply):
        before = seat.rejected
        plain(req, reply)
        owed[0] += seat.rejected - before
    seat.submit = submit
    if s["shed"]:
        seat.admit = lambda srv, req: len(srv.q) < s["shed"][req.klass]
    budget = lambda: RetryBudget(s["retry_budget"], 20) if s["retry_budget"] else None
    mid = Caller(sim, seat, s["order_timeout"], s["order_tries"] - 1, s["backoff"], budget=budget(),
                 breaker=Breaker(minimum=50) if s["breaker"] else None, propagate=True)
    order = Server(sim, "order", 200, exp(0.01), queue=1000, downstream=mid)
    edge = Caller(sim, order, s["edge_timeout"], s["edge_tries"] - 1, s["backoff"], budget=budget())
    if c["fault"]:
        a, b, slow, left = c["fault"]
        sim.at(a, setattr, seat, "slow", slow)
        sim.at(b, setattr, seat, "slow", 1.0)
        sim.at(a, setattr, seat, "workers", max(1, int(workers(s) * left)))
        sim.at(b, setattr, seat, "workers", workers(s))
    steps, people = {}, {"came": 0, "picked": 0, "bought": 0}      # steps：每分鐘 [買票的步驟成功, 全部]
    other = {"map": [0, 0], "report": [0, 0]}
    inside, outside, waits = [0], deque(), []

    def step(i):
        born = sim.now

        def done(ok, why):
            waits.append(sim.now - born)                            # 成功和失敗都算：多久才得到一個答案
            row = steps.setdefault(int(sim.now // 60), [0, 0])
            row[0] += ok
            row[1] += 1
            if ok and i == 0:
                people["picked"] += 1
            if ok and i == 2:
                people["bought"] += 1
            if ok and i < 2:
                return sim.after(sim.rng.expovariate(1 / THINK), step, i + 1)
            inside[0] -= 1                                          # 買到了，或是中途失敗離開
            if outside:
                outside.popleft()
                enter()
        edge.call(Request(sim.now, klass="pay" if i else "order"), done)

    def enter():
        inside[0] += 1
        step(0)

    def come(kind, rate):
        if sim.now >= END:
            return
        if kind == "buyer":
            people["came"] += 1
            if s["door"] and inside[0] >= s["door"]:
                outside.append(1)
            else:
                enter()
        else:
            row = other[kind]
            row[1] += 1
            if kind == "report" and s["report_off"]:
                pass                                                # 開賣前就關掉，不會送到後端
            else:
                def back(ok, why):
                    row[0] += ok
                edge.call(Request(sim.now, klass=kind), back)
        sim.after(sim.rng.expovariate(rate), come, kind, rate)
    come("buyer", BUYERS * c["crowd"])
    come("map", MAP * c["crowd"])
    come("report", REPORT)
    sim.run(END + 30)
    assert people["came"] > 100, "沒有來客，這一場不能算"
    over = c["fault"][1] / 60 if c["fault"] else 0
    good = {m: g / n for m, (g, n) in steps.items() if m < END / 60}
    back = next((m for m in range(math.ceil(over), END // 60 + 1)
                 if m < END // 60 and all(good.get(k, 0) >= 0.95 for k in range(m, END // 60))), None)
    return {"bought": people["bought"] / people["came"],
            "finish": people["bought"] / people["picked"] if people["picked"] else 0.0,
            "map": other["map"][0] / other["map"][1],
            "back": None if back is None else back - over, "good": good,
            "hits": seat.arrived / max(1, order.arrived), "wasted": seat.wasted / max(1, seat.done), "left": len(seat.q),
            "wait": pct(waits, 99.9)}


def workers(s):
    return int(s["seat_machines"] * 1.25)                           # 一台每秒 12.5 筆，每筆 0.1 秒
