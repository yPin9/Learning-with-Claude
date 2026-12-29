"""斷路器、自我節流、都不裝：下游用三種方式壞掉，各有什麼結果。

呼叫方每秒 40 筆、四類客人平均分配（例如四個場館）。下游壞掉時，失敗的請求要等滿 1 秒逾時才知道。
"""
import random
from concurrent.futures import ProcessPoolExecutor

from srelab.resilience import AdaptiveThrottle, Breaker
from srelab.sim import Caller, Recorder, Sim, open_loop

RATE, BAD_FROM, BAD_TO, END = 40, 60, 180, 240
VENUES = ("A", "B", "C", "D")


class Flaky:
    """平常 50 毫秒回覆。出事期間：broken(req, rng) 為真的請求完全不回應。"""

    def __init__(self, sim, broken):
        self.sim, self.broken, self.hits = sim, broken, 0

    def submit(self, req, reply):
        t = self.sim.now
        if BAD_FROM <= t < BAD_TO:
            self.hits += 1
            if self.broken(req, self.sim.rng):
                return                                   # 沒有回應，讓呼叫方逾時
        self.sim.after(0.05, reply, True, "ok")


class Throttle(AdaptiveThrottle):
    """讓自我節流可以放進 Caller 的 breaker 位置；亂數用模擬器的，結果才能重現。"""

    def __init__(self, sim, **kw):
        super().__init__(**kw)
        self.sim, self.log = sim, []

    def allow(self, now):
        return super().allow(now, self.sim.rng)


KINDS = {
    "完全沒有回應": lambda req, rng: True,
    "隨機三成沒有回應": lambda req, rng: rng.random() < 0.3,
    "只有場館 A 壞掉": lambda req, rng: req.klass == "A",
}
GUARDS = {
    "都不裝": lambda sim: None,
    "斷路器，門檻 50%": lambda sim: Breaker(ratio=0.5, minimum=20),
    "斷路器，門檻 20%": lambda sim: Breaker(ratio=0.2, minimum=20),
    "自我節流，看過去 120 秒": lambda sim: Throttle(sim, k=2.0, window=120.0),
    "自我節流，看過去 10 秒": lambda sim: Throttle(sim, k=2.0, window=10.0),
    "斷路器 20%，每個場館一個": "per-venue",
}


def one(job):
    broken, guard = KINDS[job[0]], GUARDS[job[1]]
    sim = Sim(24)
    down, rec = Flaky(sim, broken), Recorder(sim)
    if guard == "per-venue":
        callers = {v: Caller(sim, down, timeout=1.0, breaker=Breaker(ratio=0.2, minimum=20)) for v in VENUES}
        call = lambda req, reply: callers[req.klass].call(req, reply)
    else:
        c = Caller(sim, down, timeout=1.0, breaker=guard(sim))
        callers, call = {"all": c}, c.call
    open_loop(sim, RATE, call, rec, END, klass=lambda rng: rng.choice(VENUES))
    sim.run(END + 5)
    r = rec.between(BAD_FROM, BAD_TO)
    n = r["good"] + r["bad"]
    timeouts = sum(c.timeouts for c in callers.values())
    after = next((t - BAD_TO for t in range(BAD_TO, END, 10)
                  if (x := rec.between(t, t + 10))["good"] >= 0.95 * x["offered"]), None)
    return r["good"] / n, down.hits / (BAD_TO - BAD_FROM), timeouts / (BAD_TO - BAD_FROM), after


def quiet_day(minimum, every=2.0, err=0.05):
    """小流量：每 2 秒一筆、平常就有 5% 零星失敗，下游一整天都是好的。回傳 (跳開幾次, 被擋掉的比例)。"""
    rng, b, n, blocked = random.Random(24), Breaker(ratio=0.5, minimum=minimum, cooldown=30), 0, 0
    t = 0.0
    while t < 86400:
        t += rng.expovariate(1 / every)
        n += 1
        if b.allow(t):
            b.record(t, rng.random() >= err)
        else:
            blocked += 1
    return sum(s == "open" for _, s in b.log), blocked / n


if __name__ == "__main__":
    jobs = [(k, g) for k in KINDS for g in GUARDS]
    with ProcessPoolExecutor(3) as ex:
        out = dict(zip(jobs, ex.map(one, jobs)))
    print(f"[下游出事兩分鐘] 每秒 {RATE} 筆，逾時 1 秒")
    for kind in KINDS:
        print(f"  {kind}")
        print("    成功率  每秒還打下游  占住的 worker    修好後恢復")
        for g in GUARDS:
            ok, hits, held, after = out[kind, g]
            print(f"    {ok:6.0%}  {hits:12.0f}  {held:13.0f}  {'一分鐘內沒有' if after is None else f'{after + 10} 秒內'}  {g}")
    print("[下游一整天都沒事] 每 2 秒一筆，平常 5% 零星失敗，門檻 50%、看 10 秒")
    for m in (2, 3, 5):
        trips, share = quiet_day(m)
        print(f"  最少樣本 {m}：跳開 {trips:4} 次，擋掉 {share:.1%} 的請求")
