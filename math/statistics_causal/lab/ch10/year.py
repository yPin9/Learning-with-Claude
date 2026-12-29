"""一年的戰績：把每個顯著實驗的估計值加起來，和真正的總和比。"""
import numpy as np

from common import Z, experiments, orders_pmf, sim, txt

k, p0, p1 = orders_pmf()
true = float(k @ p1 - k @ p0)
IDEAS, YEARS = 100, 2_000
g, rows = sim.rng(4), []
for n in (2_000, 5_000, 20_000):
    good = g.random((YEARS, IDEAS)) < 0.10
    da, sa = experiments(k, p0, p1, n, YEARS * IDEAS, g)
    db, sb = experiments(k, p0, p0, n, YEARS * IDEAS, g)
    d, se = (np.where(good.ravel(), x, y).reshape(YEARS, IDEAS) for x, y in ((da, db), (sa, sb)))
    win = d / se > Z
    again = np.where(good.ravel(), experiments(k, p0, p1, n, YEARS * IDEAS, g)[0], experiments(k, p0, p0, n, YEARS * IDEAS, g)[0]).reshape(YEARS, IDEAS)
    claim, real, redo = (np.where(win, v, 0).sum(axis=1).mean() for v in (d, good * true, again))
    rows.append([f"{n:,}", f"{win.sum(axis=1).mean():.1f}", f"{(win & good).sum(axis=1).mean():.1f}", f"{claim:+.2f}", f"{real:+.2f}", f"{redo:+.2f}", f"{claim / real:.1f}"])
print(f"一年 {IDEAS} 個點子，一成有用（每個 {true:+.3f} 單），其餘完全沒用；顯著變好就上線。{YEARS:,} 年的平均")
print(txt.table(rows, ["每組幾人", "上線幾個", "其中有用", "估計值加起來", "真正加起來", "上線的重做一次", "誇大幾倍"]))
