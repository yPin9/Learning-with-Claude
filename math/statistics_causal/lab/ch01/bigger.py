"""資料變多，偏誤不會變小：重複從同一個母體抽樣。"""
import numpy as np

from common import SEEN, est, sim, txt, world

big, _ = world.card_observational(n=1_500_000, seed=101)
_, t = world.card_observational(n=1_500_000, seed=101)
y, c, true = big.orders.to_numpy(), big.card.to_numpy(), t["ATT"]
print(f"[母體] 150 萬人，對持卡人真正的效果 {true:.2f} 單")
rows = []
for n in (300, 3_000, 30_000):
    def once(g):
        i = g.integers(0, len(y), n)
        e = est.diff(y[i][c[i] == 0], y[i][c[i] == 1])
        return e.est, e.lo, e.hi
    r = sim.repeat(once, 400, seed=n)
    s = sim.score(r[:, 0], true, r[:, 1], r[:, 2])
    rows.append([f"{n:,}", f"{s['mean']:.2f}", f"{s['width']:.2f}", f"{100 * s['cover']:.0f}%"])
print(txt.table(rows, ["每次抽幾人", "估計的平均", "95% 區間的平均寬度", "區間蓋到真值"]))

print("[小實驗對大資料] 每種各做 400 次，目標都是「對持卡人的效果」")
y0, y1 = t.hidden.y0.to_numpy()[c == 1], t.hidden.y1.to_numpy()[c == 1]
rows = []
for n in (200, 2_000, 20_000):
    def trial(g):  # 從會辦卡的人裡隨機一半真的給卡、一半先不給
        i, z = g.integers(0, len(y0), n), g.random(n) < 0.5
        return [y1[i][z].mean() - y0[i][~z].mean()]
    s = sim.score(sim.repeat(trial, 400, seed=n)[:, 0], true)
    rows.append([f"隨機實驗 {n:,} 人", f"{s['bias']:+.2f}", f"{s['sd']:.2f}", f"{s['rmse']:.2f}"])
def whole(g):
    i = g.integers(0, len(y), 60_000)
    return [y[i][c[i] == 1].mean() - y[i][c[i] == 0].mean()]
s = sim.score(sim.repeat(whole, 400, seed=9)[:, 0], true)
rows.append(["直接相減 60,000 人", f"{s['bias']:+.2f}", f"{s['sd']:.2f}", f"{s['rmse']:.2f}"])
print(txt.table(rows, ["做法", "平均偏掉", "每次晃動", "典型誤差"]))
