"""期限傳遞：訂單服務把「還剩幾秒」告訴座位服務，而且座位服務真的會看。

入口等 2 秒；訂單服務呼叫座位服務的逾時寫死 10 秒（函式庫的預設值，沒有人改過）。沒有重試。
"""
from srelab.sim import Caller, Recorder, Server, Sim, exp, open_loop


def one(propagate, look):
    sim = Sim(22)
    seat = Server(sim, "seat", 10, exp(0.1), drop_expired=look)
    order = Server(sim, "order", 400, exp(0.01), queue=1000, drop_expired=look,
                   downstream=Caller(sim, seat, timeout=10, propagate=propagate))
    edge, rec = Caller(sim, order, timeout=2.0), Recorder(sim)
    late = [0, 0]                                     # 座位服務動手做的筆數、其中使用者已經離開的
    start = seat._start

    def counted(req, reply):
        late[0] += 1
        late[1] += sim.now > req.born + 2.0
        start(req, reply)
    seat._start = counted
    sim.at(30, setattr, seat, "slow", 4.0)            # 第 30 秒起變慢 4 倍，共 30 秒
    sim.at(60, setattr, seat, "slow", 1.0)
    open_loop(sim, 70, edge.call, rec, 240)
    sim.run(240)
    back = next((t for t in range(60, 240, 10) if (r := rec.between(t, t + 10))["good"] > 0.95 * r["offered"]), None)
    return late[1] / late[0], back


print("[座位服務變慢 30 秒] 入口等 2 秒，訂單服務等座位服務 10 秒")
print("  傳遞期限  座位服務檢查期限  動手時使用者已離開  變慢結束後多久恢復")
for p in (False, True):
    for look in (False, True):
        waste, back = one(p, look)
        print(f"  {'有' if p else '沒有':　<3}　　　{'有' if look else '沒有':　<3}{waste:20.0%}  "
              + (f"{back - 50:12} 秒內" if back is not None else "　　　 三分鐘內沒有恢復"))
