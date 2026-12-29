"""快取：淘汰策略、存活時間（TTL）、過期資料、驚群。"""
import bisect
import math
import random
from collections import Counter, OrderedDict
from dataclasses import dataclass


@dataclass
class Stats:
    hits: int = 0
    misses: int = 0
    stale: int = 0                 # 命中，但來源在放進快取之後已經改過
    evicted: int = 0

    @property
    def total(self): return self.hits + self.misses

    @property
    def hit_ratio(self):
        if not self.total: raise ValueError("沒有任何請求，命中率沒有意義")
        return self.hits / self.total


def zipf_keys(n_keys, n_requests, s, rng):
    """熱門程度依 1/名次^s 遞減的請求序列。s=0 是平均分布。"""
    cum, total = [], 0.0
    for k in range(1, n_keys + 1): total += 1 / k ** s; cum.append(total)
    return [bisect.bisect_left(cum, rng.random() * total) for _ in range(n_requests)]


def tracking_views(parcels, rng, views_mean=5, days=10):
    """查詢頁的請求 [(秒, 包裹)]。每個人每次來看都可能連續重新整理幾次；看完就不再回來。"""
    out = []
    for p in range(parcels):
        shipped = rng.random() * days * 86_400
        visits = max(1, round(rng.expovariate(1 / (views_mean / 2))))
        for _ in range(visits):
            t = shipped + rng.expovariate(1 / 86_400)
            for _ in range(rng.choice((1, 1, 2, 3))):
                out.append((t, p)); t += rng.uniform(5, 90)
    return sorted(out)


def simulate(trace, capacity, policy="lru", ttl=None, updates=None):
    """trace：[(秒, key)]，要照時間排好。policy：lru／fifo／lfu。
    updates：{key: [來源被修改的秒數，遞增]}，用來數有多少次命中拿到舊資料。"""
    if policy not in ("lru", "fifo", "lfu"): raise ValueError(policy)
    store, freq, st = OrderedDict(), Counter(), Stats()   # store: key -> 放進來的時間
    for t, k in trace:
        freq[k] += 1
        if k in store and (ttl is None or t - store[k] < ttl):
            st.hits += 1
            if updates:
                u = updates.get(k, ()); i = bisect.bisect_right(u, t)
                if i and u[i - 1] > store[k]: st.stale += 1
            if policy == "lru": store.move_to_end(k)
            continue
        st.misses += 1
        store.pop(k, None)
        if capacity and len(store) >= capacity:
            victim = min(store, key=freq.__getitem__) if policy == "lfu" else next(iter(store))
            del store[victim]; st.evicted += 1
        store[k] = t
    return st


def stampede(rate, compute_s, ttl, seconds, strategy="none", seed=1, beta=1.0):
    """一個熱門 key。回傳 (重算次數, 同時重算的最高數, 等待重算的請求數)。
    strategy：none＝沒命中就自己算；single＝同時只准一個人算，其他人等；early＝機率提早重算（XFetch）。"""
    if strategy not in ("none", "single", "early"): raise ValueError(strategy)
    rng = random.Random(seed)
    t, expires, running, recomputes, peak, waited = 0.0, 0.0, [], 0, 0, 0
    while (t := t + rng.expovariate(rate)) < seconds:
        for end in [e for e in running if e <= t]:
            running.remove(end); expires = max(expires, end + ttl)
        fresh = t < expires
        if strategy == "early" and fresh and not running:
            fresh = t - compute_s * beta * math.log(1 - rng.random()) < expires
        if fresh: continue
        if t >= expires: waited += 1
        if strategy == "single" and running: continue
        running.append(t + compute_s); recomputes += 1; peak = max(peak, len(running))
    return recomputes, peak, waited
