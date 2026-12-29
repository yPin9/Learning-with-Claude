"""排隊：離散事件模擬（G/G/c、先到先服務、可限制隊伍長度）、Erlang C 公式、流體積壓模型。"""
import heapq
import math
import random
from collections import deque
from dataclasses import dataclass, field

from .stats import pct


@dataclass
class Result:
    waits: list = field(default_factory=list)      # 排隊秒數（只含被服務的）
    latencies: list = field(default_factory=list)  # 排隊＋服務
    rejected: int = 0
    busy: float = 0.0
    span: float = 0.0
    servers: int = 1

    @property
    def utilization(self): return self.busy / (self.span * self.servers)

    def p(self, q): return pct(self.latencies, q)


def poisson(rate, seconds, rng):
    """平均每秒 rate 次的隨機到達時間。"""
    t, out = 0.0, []
    while (t := t + rng.expovariate(rate)) < seconds: out.append(t)
    return out


def exponential(mean_s, rng): return lambda: rng.expovariate(1 / mean_s)


def constant(s): return lambda: s


def lognormal(mean_s, sigma, rng):
    """平均為 mean_s 的對數常態；sigma 越大，尾巴越長。"""
    mu = math.log(mean_s) - sigma ** 2 / 2
    return lambda: rng.lognormvariate(mu, sigma)


def simulate(arrivals, service, servers, max_queue=None):
    """arrivals 要遞增；service() 回傳一次服務秒數；max_queue 是最多幾個人在等，超過就拒絕。"""
    if not arrivals: raise ValueError("沒有任何到達")
    free = [0.0] * servers
    waiting = deque()              # 還沒開始的人的開始時間
    r = Result(servers=servers)
    for a in arrivals:
        while waiting and waiting[0] <= a: waiting.popleft()
        if max_queue is not None and free[0] > a and len(waiting) >= max_queue:
            r.rejected += 1; continue
        s = service(); start = max(a, free[0])
        heapq.heapreplace(free, start + s)
        if start > a: waiting.append(start)
        r.waits.append(start - a); r.latencies.append(start - a + s); r.busy += s
    r.span = max(max(free), arrivals[-1])
    return r


def erlang_c(rate, mean_s, servers):
    """M/M/c：到達者要等的機率。rate×mean_s ≥ servers 時沒有穩定狀態。"""
    a = rate * mean_s
    if a >= servers: return 1.0
    blocked = 1.0  # 先遞迴算 Erlang B（數值一直在 0～1，位置很多也不會溢位），再換成 Erlang C
    for k in range(1, servers + 1): blocked = a * blocked / (k + a * blocked)
    rho = a / servers
    return blocked / (1 - rho * (1 - blocked))


def mmc_wait(rate, mean_s, servers):
    """M/M/c 平均排隊秒數；不穩定時回傳無限大。"""
    a = rate * mean_s
    return math.inf if a >= servers else erlang_c(rate, mean_s, servers) * mean_s / (servers - a)


def mmc_sim(rate, mean_s, servers, seconds=600, seed=1):
    rng = random.Random(seed)
    return simulate(poisson(rate, seconds, rng), exponential(mean_s, rng), servers)


def backlog(arrivals_per_slot, capacity_per_slot):
    """流體模型：每個時段進來多少、最多做多少。回傳每個時段結束時的積壓量。
    積壓 ÷ 處理速度＝此刻排在最後那一筆還要等多久。"""
    left, out = 0.0, []
    for x in arrivals_per_slot:
        left = max(0.0, left + x - capacity_per_slot); out.append(left)
    return out
