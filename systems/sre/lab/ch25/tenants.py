"""一家主辦單位送太多，誰付代價？座位服務每秒做得完 100 筆，隊伍上限 20，180 家共用。

兩個情境的數字一樣大，性質相反：A 是報表腳本失控，B 是正當的大型開賣。
"""
from concurrent.futures import ProcessPoolExecutor

from ch02.text import pad
from srelab.resilience import TokenBucket
from srelab.sim import Recorder, Server, Sim, exp, open_loop

OTHERS, END = 40.0, 120          # 其他 179 家合計每秒 40 筆
POLICIES = ("只有隊伍上限", "總量限每秒 80 筆", "每家固定每秒 5 筆", "忙的時候才照份額", "同上，開賣那家份額加大")


def one(job):
    policy, big = job
    sim = Sim(25)
    seat = Server(sim, "seat", 10, exp(0.1), queue=20)
    recs = {k: Recorder(sim) for k in ("big", "others")}
    total, quota = TokenBucket(80, 80), {}

    def within(who, rate):
        return quota.setdefault(who, TokenBucket(rate, rate * 2)).allow(sim.now)

    def entry(kind):
        def go(req, reply):
            who = "big" if kind == "big" else sim.rng.randrange(179)
            share = 55 if policy == POLICIES[4] and who == "big" else 5
            if policy == POLICIES[1] and not total.allow(sim.now):
                return reply(False, "limited")
            if policy == POLICIES[2] and not within(who, 5):
                return reply(False, "limited")
            if policy in POLICIES[3:] and not within(who, share) and len(seat.q) > 0:
                return reply(False, "over-quota")      # 份額內永遠放行；超過的，有空位才放
            seat.submit(req, reply)
        return go
    open_loop(sim, big, entry("big"), recs["big"], END)
    open_loop(sim, OTHERS, entry("others"), recs["others"], END)
    sim.run(END + 5)
    out = []
    for r in recs.values():
        x = r.between(0, END + 10)
        assert x["offered"], "沒有來客"
        out.append((x["good"] / x["offered"], x["good"] / END))
    return out


if __name__ == "__main__":
    cases = [("A 報表腳本失控，那一家每秒 300 筆", 300.0), ("B 正當的大型開賣，那一家每秒 55 筆", 55.0)]
    jobs = [(p, big) for _, big in cases for p in POLICIES]
    with ProcessPoolExecutor(3) as ex:
        out = dict(zip(jobs, ex.map(one, jobs)))
    for title, big in cases:
        print(f"[{title}] 其他 179 家合計每秒 40 筆")
        print("  那一家成功  其他家成功  每秒總共做完")
        for p in POLICIES:
            (b, bn), (o, on) = out[p, big]
            print(f"  {b:10.0%}  {o:10.0%}  {bn + on:12.0f}  {p}")
