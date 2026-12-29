"""各種分組單位放在一起：偏誤、晃動、典型誤差。"""
import numpy as np
from common import DAYS, R, T, blocks, city, gap, run, sim, truth, txt, wmean

REPS = 200


def one(g, uneven):
    town = city(int(g.integers(1 << 40)), uneven=uneven)
    d, real, out = town[0], truth(town), []
    m = g.binomial(d, .5)
    old, new = run(town, m)
    out.append(wmean(new, m) - wmean(old, d - m) - real)
    region = np.tile(g.permutation(np.repeat([0, 1], R // 2)), DAYS)[:, None] * np.ones((1, T), int)
    for a in [region] + [blocks(g, s)[0] for s in (2, 4, 6, 8, 12, 24)]:
        old, new = run(town, d * a)
        y = np.where(a == 1, new, old)
        out += [gap(y, d, a) - real]
    return out + [real]


names = ["每一單", "每一區，14 天不變"] + [f"切換式，{h} 小時" for h in (1, 2, 3, 4, 6)] + ["切換式，整天"]
count = ["約 45 萬", "40"] + [f"{R * DAYS * T // s:,}" for s in (2, 4, 6, 8, 12, 24)]
for uneven, note in ((0, "工廠預設：每一區都一樣忙"), (.10, "現實一點：有的區長期缺人，有的區長期有餘")):
    e = sim.repeat(lambda g: one(g, uneven), REPS, seed=170)
    rows = [[n, c, f"{e[:, -1].mean() + b:+.2f}", f"{b:+.2f}", f"{s:.2f}", f"{np.hypot(b, s):.2f}"]
            for n, c, b, s in zip(names, count, e[:, :-1].mean(0), e[:, :-1].std(0, ddof=1))]
    print(f"[{note}] 40 區、14 天，{REPS} 次；真值平均 {e[:, -1].mean():.2f} 分")
    print(txt.table(rows, ["用什麼分組", "幾個單位", "平均估計", "偏誤", "晃動", "典型誤差"]))
