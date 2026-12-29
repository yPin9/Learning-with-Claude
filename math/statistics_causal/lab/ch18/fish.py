"""二十個分群裡挑最好的一個，再看它在新資料上剩多少。"""
import numpy as np
from common import est, sim, txt

G, N, R = 20, 1_000, 5_000  # 二十群、每群每組一千人


def once(g, spread):
    tau = g.normal(0.05, spread, G)  # 每群真正的效果；spread＝0 就是大家都一樣
    se = np.sqrt(2 / (N / 2))  # 各拿一半的人
    first, second = tau + g.normal(0, se, G), tau + g.normal(0, se, G)
    full = (first + second) / 2
    i, j = first.argmax(), full.argmax()
    return [full[j], tau[j], first[i], second[i]]


print(f"[二十個分群，平均效果 0.05] {R:,} 次")
rows = []
for k, s in (("每群效果都一樣", 0.0), ("每群真的不同（標準差 0.05）", 0.05)):
    m = sim.repeat(lambda g: once(g, s), R, seed=20).mean(0)
    rows.append([k, *(f"{v:+.3f}" for v in m)])
print(txt.table(rows, ["情況", "全部一起挑：成績", "它的真值", "前半挑：成績", "後半驗證"]))
