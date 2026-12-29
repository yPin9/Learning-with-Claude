"""殘留效應：同樣是新法，前一個區塊用什麼，差多少。3 小時一換，看 19:00 切換之後。"""
import numpy as np
from common import CLOCK, blocks, city, gap, run, txt, wmean

g, y, d, A = np.random.default_rng(171), [], [], []
for s in range(60):
    town = city(1000 + s)
    a, _ = blocks(g, 6)
    old, new = run(town, town[0] * a)
    y.append(np.where(a == 1, new, old)); d.append(town[0]); A.append(a)
y, d, A = map(np.concatenate, (y, d, A))
rows = []
for now, name in ((1, "新法"), (0, "舊法")):
    for prev in (now, 1 - now):
        m = (A[:, 18] == now) & (A[:, 17] == prev)
        rows.append([f"{name}，前一段是{'新法' if prev else '舊法'}"] + [f"{wmean(y[m, k], d[m, k]):.1f}" for k in range(18, 24)])
print("[19:00 換過之後] 每半小時的平均送達分鐘（60 次實驗合併）")
print(txt.table(rows, ["19:00 起用", *CLOCK[18:]]))
print("[每個時刻的「新減舊」] 三小時一換，切換點在 13:00、16:00、19:00")
pure = [np.concatenate([run(city(1000 + s), city(1000 + s)[0] * v)[v] for s in range(20)]).mean(0) for v in (0, 1)]
sw = [wmean(y[:, k], d[:, k] * A[:, k]) - wmean(y[:, k], d[:, k] * (1 - A[:, k])) for k in range(24)]
show = list(range(14, 24))
print(txt.table([["切換式量到"] + [f"{sw[k]:+.0f}" for k in show], ["真正的差"] + [f"{pure[1][k] - pure[0][k]:+.0f}" for k in show]], ["", *[CLOCK[k] for k in show]]))
