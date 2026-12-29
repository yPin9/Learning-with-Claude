"""拿到一個模擬器，先問它憑什麼可信。三種查法：對公式、對守恆、對極端情況。"""
import math
import random
import sys

sys.path.insert(0, ".")
from sdlab import queueing as q
from sdlab.stats import mean, table

rate, s, c = 70, .1, 8              # 每秒 70 個請求、平均 100 毫秒、8 個位置 → 使用率 87.5%
want = q.mmc_wait(rate, s, c) * 1000
print(f"[對公式] 每秒 {rate} 次、平均 {s * 1000:.0f} ms、{c} 個位置；Erlang C 公式的平均排隊 {want:.1f} ms")
rows = []
for sec in (30, 300, 3000):
    w = [mean(q.mmc_sim(rate, s, c, sec, seed).waits) * 1000 for seed in range(1, 6)]
    rows.append((f"模擬 {sec} 秒", *(f"{x:.1f}" for x in w), f"{max(abs(x / want - 1) for x in w):.0%}"))
table(rows, ["五個種子各跑一次", "1", "2", "3", "4", "5", "最大誤差"], right=range(1, 7))

rng = random.Random(7); a = q.poisson(rate, 300, rng); r = q.simulate(a, q.exponential(s, rng), c)
ends = [x + l for x, l in zip(a, r.latencies)]
area = n = prev = 0
for t, d in sorted([(x, 1) for x in a] + [(x, -1) for x in ends]): area += n * (t - prev); n += d; prev = t
print("[對守恆] 平均在系統裡的人數：逐時數 {:.3f}，到達率×停留時間 {:.3f}".format(area / prev, len(a) / prev * mean(r.latencies)))

print("[對極端] 每秒 1 次：平均排隊 {:.3f} ms；每秒 81 次（位置只夠 80 次）：公式說 {}".format(
    mean(q.mmc_sim(1, s, c, 3000).waits) * 1000, "無限大" if math.isinf(q.mmc_wait(81, s, c)) else "有限"))
for sec in (60, 600, 6000):
    print(f"         每秒 81 次，跑 {sec:>4} 秒，最後 1% 的人平均排隊 {mean((w := q.mmc_sim(81, s, c, sec).waits)[-len(w) // 100:]):.1f} 秒")
