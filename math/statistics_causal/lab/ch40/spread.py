"""平均的區間很窄，不代表每個人都變好。"""
import numpy as np
from common import est, result, sim, txt

old, new, _ = result()
a, b = np.sort(old.spend.to_numpy()), new.spend.to_numpy()
d = est.diff(a, b)
below, upto = np.searchsorted(a, b, "left"), np.searchsorted(a, b, "right")
win, tie = below.mean() / len(a), (upto - below).mean() / len(a)
print(f"[平均] 每人兩週消費：新版 − 舊版 {d.est:+.1f} 元（{d.lo:.1f}～{d.hi:.1f}），p {d.p:.4f}")
print(f"[隨便抽兩個人] 新版那位花得多 {100 * win:.1f}%、舊版那位花得多 {100 * (1 - win - tie):.1f}%、一樣 {100 * tie:.1f}%；平手各算一半 → {100 * (win + tie / 2):.1f}%")
q = lambda v: np.quantile(v, [.1, .25, .5, .75, .9])
print(txt.table([[n, *(f"{x:.0f}" for x in q(v))] for n, v in (("舊版", a), ("新版", b))], ["每人消費（元）", "P10", "P25", "P50", "P75", "P90"]))
g = sim.rng(40)
print("[人數變多] 效果相同，只改每組人數；有放回重抽 200 次的平均")
rows = []
for n in (500, 5_000, 50_000):
    w, s = [], []
    for _ in range(200):
        x, y = np.sort(a[g.integers(0, len(a), n)]), b[g.integers(0, len(b), n)]
        w.append(2 * 1.96 * np.sqrt(x.var() / n + y.var() / n))
        s.append((np.searchsorted(x, y, "left").mean() + np.searchsorted(x, y, "right").mean()) / 2 / n)
    rows.append([f"{n:,}", f"{np.mean(w):.0f}", f"{100 * np.mean(s):.1f}%"])
print(txt.table(rows, ["每組人數", "平均差距的區間寬度（元）", "新版那位花得比較多"]))
