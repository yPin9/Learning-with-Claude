"""六個人、二十種抽法，全部列出來。"""
from itertools import combinations

import numpy as np
from common import txt

y0 = np.array([1, 4, 2, 0, 6, 2])
y1 = np.array([2, 6, 2, 1, 7, 3])
print(txt.table([[c, a, b, b - a] for c, a, b in zip("甲乙丙丁戊己", y0, y1)] + [["平均", f"{y0.mean():.2f}", f"{y1.mean():.2f}", f"{(y1 - y0).mean():.2f}"]],
                ["人", "沒有卡", "有卡", "效果"]))
gaps = {}
for pick in combinations(range(6), 3):
    rest = [i for i in range(6) if i not in pick]
    gaps["".join("甲乙丙丁戊己"[i] for i in pick)] = y1[list(pick)].mean() - y0[rest].mean()
v = np.array(list(gaps.values()))
low, high = min(gaps, key=gaps.get), max(gaps, key=gaps.get)
print(f"{len(v)} 種抽法：最小 {v.min():+.2f}（送給{low}）、最大 {v.max():+.2f}（送給{high}）")
print("全部排出來：" + " ".join(f"{x:+.1f}" for x in np.sort(v)))
print(f"二十個差距的平均 {v.mean():.2f}，真正的平均效果 {(y1 - y0).mean():.2f}")
