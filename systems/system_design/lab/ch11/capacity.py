"""要多大的快取？先用 Little's Law 估，再看容量不夠時三種淘汰策略差多少。"""
import random
import sys

sys.path.insert(0, ".")
from sdlab import cachesim, case
from sdlab.stats import table

peak = case.per_second(5)[1]
for ttl, hit in ((60, .24), (300, .43)):
    n = peak * (1 - hit) * ttl; print(f"[查詢頁] TTL {ttl} 秒：每秒放進 {peak * (1 - hit):.0f} 份 × 留 {ttl} 秒 ＝ 同時 {n:,.0f} 份；一份 2 KB，共 {n * 2 / 1024:.0f} MB")
rng = random.Random(case.SEED); KEYS, N = 5_000, 40_000
print(f"[有熱門項目的流量] {KEYS:,} 個東西、{N:,} 次請求；前 1% 的東西占多少請求看 s")
rows = []
for s in (0, .8, 1.1):
    ks = cachesim.zipf_keys(KEYS, N, s, rng); tr = [(i, k) for i, k in enumerate(ks)]; top = sum(k < KEYS // 100 for k in ks) / N
    for policy in ("fifo", "lru", "lfu"):
        rows.append((f"s={s}，前 1% 占 {top:.0%}", policy.upper(), *(f"{cachesim.simulate(tr, int(KEYS * c), policy).hit_ratio:.0%}" for c in (.01, .05, .2, 1))))
table(rows, ["流量", "淘汰", "放得下 1%", "5%", "20%", "全部"], right=range(2, 6))
