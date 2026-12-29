"""標準誤要以什麼為單位。A/A：新法和舊法完全一樣，看誤報。"""
import numpy as np
from common import DAYS, R, T, blocks, city, est, run, sim, txt

REPS = 400
clock = np.tile(np.arange(T), R * DAYS)
C = (clock[:, None] == np.arange(T)).astype(float)


def one(g, size=4):
    town = city(int(g.integers(1 << 40)))
    a, b = blocks(g, size)
    y = run(town, 0 * town[0], save=0, detour=0)[0].ravel()
    out, w, av = [], town[0].ravel().astype(float), a.ravel().astype(float)
    # 先扣掉每個時刻的平均（和把 24 個時刻的虛擬變數放進迴歸相同），剩下一元迴歸
    tab = lambda v: np.bincount(clock, v * w, T) / np.bincount(clock, w, T)  # noqa: E731
    yy, aa = y - tab(y)[clock], av - tab(av)[clock]
    top = (w * aa * aa).sum()
    beta = (w * aa * yy).sum() / top
    s = w * aa * (yy - beta * aa)
    for unit in (np.arange(len(y)), b.ravel(), np.repeat(np.arange(R * DAYS), T)):
        k = np.unique(unit, return_inverse=True)[1]
        G = k.max() + 1
        se = np.sqrt((np.bincount(k, s) ** 2).sum() * G / (G - 1)) / top
        out += [beta, se]
    return out


for size, name in ((4, "2 小時"), (8, "4 小時")):
    r = sim.repeat(lambda g: one(g, size), REPS, seed=173)
    rows = []
    for j, unit in enumerate(("每區每半小時一列", "每個區塊", "每區每天")):
        p, m = sim.rate(np.abs(r[:, 2 * j]) > 1.96 * r[:, 2 * j + 1])
        rows.append([unit, f"{r[:, 2 * j].std(ddof=1):.2f}", f"{r[:, 2 * j + 1].mean():.2f}", f"{100 * p:.1f}%（±{200 * m:.1f}）"])
    print(f"[A/A，{name}一換] {REPS} 次；實際晃動對算出來的標準誤")
    print(txt.table(rows, ["以什麼為單位", "實際晃動", "平均標準誤", "誤報"]))
