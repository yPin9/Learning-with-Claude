"""過載之後：做完的筆數（throughput）和還有人要的筆數（goodput）分道揚鑣。"""
from concurrent.futures import ProcessPoolExecutor

from srelab.sim import Recorder, Server, Sim, exp, open_loop

CAP, PATIENCE, LONG = 100, 1.0, 120       # 每秒做得完 100 筆；對方等 1 秒；每格模擬 2 分鐘
POLICIES = {
    "無上限，先到先做": {},
    "隊伍上限 20": dict(queue=20),
    "無上限，後到先做": dict(policy="lifo"),
    "無上限，丟過期的": dict(drop_expired=True),
}
LOADS = (0.5, 0.8, 0.95, 1.1, 1.5, 2.0)


def one(job):
    load, kw = job
    sim = Sim(21)
    rec, s = Recorder(sim), Server(sim, "seat", 10, exp(0.1), **kw)
    # patience：1 秒後對方就走了；slow：超過 1 秒才回來的不算成功
    open_loop(sim, load * CAP, s.submit, rec, LONG, patience=PATIENCE, slow=PATIENCE)
    sim.run(LONG)
    r = rec.between(LONG / 2, LONG)       # 看後半段，前半段讓隊伍有時間長出來
    return s.done / LONG, r["good"] / (LONG / 2), s.rejected / s.arrived, len(s.q)


if __name__ == "__main__":
    limits = (0, 5, 20, 80, 200, 1000)
    jobs = [(x, kw) for kw in POLICIES.values() for x in LOADS]
    jobs += [(x, dict(queue=q)) for q in limits for x in (0.8, 1.5)]
    with ProcessPoolExecutor(3) as ex:
        out = list(ex.map(one, jobs))
    n = len(LOADS)
    print("[每秒來幾筆] 容量是每秒 100 筆，對方只等 1 秒")
    print("  " + "".join(f"{x * CAP:7.0f}" for x in LOADS))
    print("[每秒做完幾筆] 無上限，先到先做")
    print("  " + "".join(f"{r[0]:7.0f}" for r in out[:n]))
    print("[每秒幾筆還有人要]")
    for i, name in enumerate(POLICIES):
        print("  " + "".join(f"{r[1]:7.0f}" for r in out[i * n:(i + 1) * n]) + f"   {name}")
    print(f"[兩分鐘後還在排隊的] 每秒來 150 筆、無上限先到先做：{out[4][3]:,} 筆，要 {out[4][3] / CAP:.0f} 秒才做得完")
    print("[隊伍上限設多長]")
    print("  上限  排滿要等  每秒 80 筆時被拒絕  每秒 150 筆時有人要的")
    for i, q in enumerate(limits):
        calm, hot = out[len(POLICIES) * n + 2 * i:][:2]
        print(f"  {q:4}  {q / CAP:5.2f} 秒  {calm[2]:16.1%}  {hot[1]:14.0f}")
