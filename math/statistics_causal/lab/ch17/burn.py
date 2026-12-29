"""丟掉切換後的前幾格：切換時間固定，和每天隨機錯開。"""
import numpy as np
from common import blocks, city, gap, run, sim, truth, txt

REPS = 200
plans = [(4, False), (6, False), (6, True), (8, True)]


def one(g):
    town = city(int(g.integers(1 << 40)))
    d, real, out = town[0], truth(town), []
    for size, shift in plans:
        a, b = blocks(g, size, shift=shift)
        old, new = run(town, d * a)
        y = np.where(a == 1, new, old)
        start = np.maximum.accumulate(np.where(np.diff(b, axis=1, prepend=-1) != 0, np.arange(24), 0), axis=1)
        age = np.arange(24) - start + 99 * (start == 0)  # 當天第一段從空的系統開始，不必丟
        out += [gap(y, d, a, keep=age >= k) - real for k in range(4)]
    return out


e = sim.repeat(one, REPS, seed=172).reshape(REPS, len(plans), 4)
rows = []
for i, (size, shift) in enumerate(plans):
    b, s = e[:, i].mean(0), e[:, i].std(0, ddof=1)
    rows.append([f"{size // 2} 小時，{'隨機錯開' if shift else '固定時刻'}"] + [f"{x:+.2f}／{v:.2f}" for x, v in zip(b, s)])
print(f"[丟掉每段的前幾個半小時] 偏誤／晃動，{REPS} 次")
print(txt.table(rows, ["切換方式", "不丟", "丟 1 格", "丟 2 格", "丟 3 格"]))
