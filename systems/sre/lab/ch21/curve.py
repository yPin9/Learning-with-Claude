"""利用率與等待：同一條曲線，一個 worker 和十個 worker；波動拿掉之後又是什麼樣子。"""
from srelab.sim import Recorder, Server, Sim, exp, fixed, open_loop, pct

MS, LONG = 100, 3000          # 每筆平均 100 毫秒；每格模擬 3000 秒


def random_arrivals(workers, rho, service):
    sim = Sim(21)
    rec, s = Recorder(sim), Server(sim, "seat", workers, service)
    open_loop(sim, rho * workers * 1000 / MS, s.submit, rec, LONG)
    sim.run(LONG)
    return rec.between(LONG * 0.1, LONG)["lat"]


def even_arrivals(rho):
    """完全規律：固定間隔來一個、每筆剛好 100 毫秒。"""
    sim = Sim(21)
    rec, s = Recorder(sim), Server(sim, "seat", 1, fixed(MS / 1000))

    def tick():
        born = sim.now
        s.submit(type("R", (), {"deadline": float("inf")})(), lambda ok, why: rec.result(born, ok, why))
        sim.after(MS / 1000 / rho, tick)
    tick()
    sim.run(300)
    return rec.between(30, 300)["lat"]


mean = lambda xs: sum(xs) / len(xs) * 1000
print("[從到達到做完，平均幾毫秒] 每筆工作平均 100 毫秒")
print("  忙碌比例  公式 1/(1−ρ)  1 個 worker  10 個 worker  10 個的 p99  來得很規律")
for rho in (0.5, 0.7, 0.8, 0.9, 0.95):
    one, ten = random_arrivals(1, rho, exp(0.1)), random_arrivals(10, rho, exp(0.1))
    print(f"  {rho:7.0%}  {MS / (1 - rho):12,.0f}  {mean(one):10,.0f}  {mean(ten):11,.0f}  {pct(ten, 99) * 1000:10,.0f}"
          f"  {mean(even_arrivals(rho)):10,.0f}")
