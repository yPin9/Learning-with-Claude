"""為什麼不能用到九成：同樣停頓 10 秒，平常越忙，恢復得越久。"""
from srelab.sim import Recorder, Server, Sim, exp, open_loop

CAP, STALL, AT = 100, 10, 60


def recover(rho, seed):
    """第 60 秒起座位服務完全停頓 10 秒。回傳：積了幾筆、停頓結束後幾秒，連續 5 秒的等待才回到 1 秒內。"""
    sim = Sim(seed)
    rec, s = Recorder(sim, bucket=1), Server(sim, "seat", 10, exp(0.1))
    open_loop(sim, rho * CAP, s.submit, rec, 900)
    peak = [0]
    def stall():
        s.workers = 0
    def resume():
        peak[0] = len(s.q)
        s.workers = 10
        while s.q and s.busy < s.workers:
            s._start(*s.q.popleft())
    sim.at(AT, stall)
    sim.at(AT + STALL, resume)
    sim.run(900)
    calm = 0
    for t in range(AT + STALL, 900):
        lat = rec.between(t, t + 1)["lat"]
        calm = calm + 1 if lat and max(lat) < 1.0 else 0
        if calm == 5:
            return peak[0], t - 4 - AT - STALL
    return peak[0], None


print("[停頓 10 秒之後] 容量每秒 100 筆，隊伍沒有上限")
print("  平常忙碌  積了幾筆  空出來的手  估算恢復  三個種子實際幾秒")
for rho in (0.5, 0.6, 0.7, 0.8, 0.9, 0.95):
    runs = [recover(rho, seed) for seed in (1, 2, 3)]
    n = sum(r[0] for r in runs) / 3
    spare = CAP * (1 - rho)
    print(f"  {rho:7.0%}  {n:7.0f}  {spare:6.0f} 筆/秒  {n / spare:5.0f} 秒  "
          + "、".join("沒恢復" if r[1] is None else str(r[1]) for r in runs))
