"""壓測的劇本決定你會發現什麼。INC-25 的模型：同一套系統，四種劇本，兩種設定。"""
from concurrent.futures import ProcessPoolExecutor

from ch02.text import pad
from srelab import onsale
from srelab.sim import Sim

# 劇本：(尖峰每秒幾筆, 人潮幾分鐘剩三分之一, 座位服務變慢幾秒, 變慢幾倍)
PLANS = {
    "平均流量，跑十分鐘": (25, 1e9, 0, 1),
    "開賣的尖峰": (60, 40, 0, 1),
    "開賣尖峰的 1.5 倍": (90, 40, 0, 1),
    "開賣的尖峰＋座位服務慢 3 秒": (60, 40, 3, 4),
}
CONFIGS = {"二月的設定": {}, "加重試預算與隊伍上限": dict(budget=True, seat_queue=20)}


def one(job):
    plan, conf = job
    peak, decay, sec, slow = PLANS[plan]
    s = onsale.Setup(peak=peak, decay_min=decay, trigger=(60, 60 + sec), slow=slow, minutes=5, **CONFIGS[conf])
    rows = onsale.table(onsale.run(s))
    assert rows[-1][1] > 0, "沒有來客"
    return min(r[3] for r in rows), rows[-1][3]


def zones(hot, workers=10, locked=0.09, rest=0.01, seconds=300):
    """10 個座位區，鎖定座位時同一區一次只能一筆；hot 是搶同一區的比例。回傳每秒最多做完幾筆。"""
    sim, busy, line, done = Sim(3), set(), {}, [0]

    def go():
        z = 0 if sim.rng.random() < hot else sim.rng.randrange(10)
        if z in busy:
            line.setdefault(z, []).append(1)
        else:
            hold(z)

    def hold(z):
        busy.add(z)
        sim.after(sim.rng.expovariate(1 / locked), release, z)

    def release(z):
        done[0] += 1
        busy.discard(z)
        if line.get(z):
            line[z].pop()
            hold(z)
        sim.after(sim.rng.expovariate(1 / rest), go)
    for _ in range(workers):
        go()
    sim.run(seconds)
    return done[0] / seconds


if __name__ == "__main__":
    jobs = [(p, c) for p in PLANS for c in CONFIGS]
    with ProcessPoolExecutor(3) as ex:
        out = dict(zip(jobs, ex.map(one, jobs)))
    print("[同一套系統，換劇本] 模擬五分鐘，每分鐘算一次成功率：最差的一分鐘／最後一分鐘")
    print("  " + "".join(pad(c, 24) for c in CONFIGS) + "劇本")
    for p in PLANS:
        print("  " + "".join(pad(f"{out[p, c][0]:.0%}／{out[p, c][1]:.0%}", 24) for c in CONFIGS) + p)
    print("[大家搶同一區] 10 個 worker，每筆約 0.1 秒；同一區一次只能鎖一筆。每秒最多做完幾筆")
    for hot, name in ((0.0, "座位平均分散在 10 區"), (0.3, "三成的人搶搖滾區"), (0.7, "七成的人搶搖滾區")):
        print(f"  {zones(hot):4.0f}  {name}")
