"""代理指數：用沒拿券的人學「習慣天數 → 之後的單數」，再乘上券對習慣的效果。"""
import numpy as np
from common import STRUCT, est, jump, money, quick, sim, slope, txt, world

df, truth = world.coupon_longterm()
c, arm = df[df.arm == 0], df.arm.to_numpy()
used = df.loc[df.arm == 1, ["w1", "w2", "w3"]].sum(axis=1).mean()
eff = {k: est.diff(df[k][arm == 0], df[k][arm == 1]) for k in ("early", "habit", "late")}
print(f"[四週時看得到的] 前四週單數 {eff['early'].est:+.2f}、習慣天數 {eff['habit'].est:+.2f} 天")
rows = []
for name, cols in (("習慣天數", ["habit"]), ("習慣天數，扣掉前期單數", ["habit", "orders_pre"]),
                   ("習慣天數＋前四週單數，扣掉前期單數", ["habit", "early", "orders_pre"])):
    _, b = slope(c.late, *[c[k] for k in cols])
    pred = sum(b[i + 1] * eff[k].est for i, k in enumerate(cols) if k != "orders_pre")
    rows.append([name, f"{b[1]:.2f}", f"{pred:+.2f}", f"{money(eff['early'].est, pred, used):+.0f}"])
rows.append(["半年後直接量", "—", f"{eff['late'].est:+.2f}", f"{money(eff['early'].est, eff['late'].est, used):+.0f}"])
rows.append(["打開答案", f"{STRUCT:.2f}", f"{truth['late']:+.2f}", f"{money(truth['early'], truth['late'], used):+.0f}"])
print(f"[沒拿券的人] 習慣天數和第 5～26 週單數的相關 {np.corrcoef(c.habit, c.late)[0, 1]:.2f}")
print("[預測第 5～26 週]")
print(txt.table(rows, ["用什麼預測", "每多一天多幾單", "券的長期效果", "每人賺賠 NT$"]))
print(f"  直接量的 95% 區間 {eff['late'].lo:+.2f}～{eff['late'].hi:+.2f}")
arm, h, y, lam = quick(np.random.default_rng(193), 200_000, 0.18)
m = arm == 0
print(f"[把看不見的真正需求補進迴歸] 只用沒拿券的人：每多一天多 {slope(y[m], h[m], lam[m])[0]:.2f} 單；不補是 {slope(y[m], h[m])[0]:.2f}")


def again(g):
    arm, h, y, lam = quick(g, 40_000, 0.18)
    m = arm == 0
    return slope(y[m], h[m], g.poisson(lam)[m])[0] * jump(h, arm), jump(y, arm)


r = sim.repeat(again, 300, seed=194)
print("[同一個實驗重做 300 次] 真值 +0.46")
print(txt.table([[n, f"{r[:, i].mean():+.2f}", f"{r[:, i].std(ddof=1):.2f}"] for i, n in enumerate(("代理指數（扣前期）", "半年後直接量"))], ["", "平均", "晃動"]))
