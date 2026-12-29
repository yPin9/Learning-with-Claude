"""故意弄壞：把「找最早有空的位置」改成「輪流指派」。程式不會當，數字看起來也像真的。"""
import random
import sys

sys.path.insert(0, ".")
from sdlab import queueing as q
from sdlab.stats import mean


def round_robin(arrivals, service, servers):
    free, waits = [0.0] * servers, []
    for i, a in enumerate(arrivals):
        k = i % servers; start = max(a, free[k]); free[k] = start + service(); waits.append(start - a)
    return waits


rate, s, c = 70, .1, 8; want = q.mmc_wait(rate, s, c) * 1000
rng = random.Random(1); got = mean(round_robin(q.poisson(rate, 3000, rng), q.exponential(s, rng), c)) * 1000
print(f"公式 {want:.1f} ms，弄壞的模擬 {got:.1f} ms，差 {got / want:.1f} 倍 → {'抓到了' if abs(got / want - 1) > .15 else '沒抓到'}")
sys.exit(0 if abs(got / want - 1) > .15 else 1)
