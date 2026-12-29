"""有人湊單衝過門檻。估計值、平衡檢查、人數檢查，誰會發現？先看一份，再換 120 份。"""
import numpy as np
from common import CUT, density, est, txt, world

data = {name: world.points_gift(manipulation=m) for name, m in (("沒人衝線", False), ("有人衝線", True))}
print("[每 10 點有幾個人]")
rows = []
for a in range(240, 360, 10):
    rows.append([f"{a}–{a + 10} 點"] + [f"{((d.points >= a) & (d.points < a + 10)).sum()}" for d, _ in data.values()])
print(txt.table(rows[:6] + [["── 門檻 ──", "", ""]] + rows[6:], ["", *data]))
out = []
for name, (d, t) in data.items():
    a, b, z = density(d.points)
    e, p = est.rdd(d.orders, d.points, CUT, 80), est.rdd(d.orders_pre, d.points, CUT, 80)
    out.append([name, f"{e.est:+.2f}（{e.lo:.2f}～{e.hi:.2f}）", f"{p.est:+.2f}（p {p.p:.2f}）", f"{a:.0f} → {b:.0f}", f"{z:.1f}"])
print("[同一份資料的三種檢查，±80 點；人數用 ±60 點、5 點一格] 真值 +1.10")
print(txt.table(out, ["", "估計", "前期單數的落差", "門檻兩側每格人數", "差幾個標準誤"]))
d, t = data["有人衝線"]
h = t.hidden
q, next_door = h.pushed, (d.points >= 300) & (d.points < 310) & ~h.pushed
print(f"[打開工廠] 衝線的 {q.sum()} 人：前期 {d.orders_pre[q].mean():.2f} 單，沒有卡時這四週會點 {h.y0[q].mean():.2f} 單")
print(f"  本來就在 300–310 點的 {next_door.sum()} 人：前期 {d.orders_pre[next_door].mean():.2f} 單，沒有卡時 {h.y0[next_door].mean():.2f} 單")

R, res = 120, {}
for name, m in (("沒人衝線", False), ("有人衝線", True)):
    v = []
    for s in range(R):
        d, _ = world.points_gift(manipulation=m, seed=3300 + s)
        x, y = d.points.to_numpy(), d.orders.to_numpy()
        far = lambda lo, hi: (x < lo) | (x >= hi)
        k, k2 = far(270, 320), far(295, 305)
        e = [est.rdd(y, x, CUT, 80), est.rdd(y[k2], x[k2], CUT, 120), est.rdd(y[k], x[k], CUT, 120)]
        v.append([abs(density(x)[2]) > 1.96, est.rdd(d.orders_pre, x, CUT, 80).p < 0.05] + [c for i in e for c in (i.est, i.lo <= 1.1 <= i.hi)])
    res[name] = np.array(v, float)
print(f"[換 {R} 份資料] 檢查響了幾成")
print(txt.table([[c] + [f"{100 * res[n][:, j].mean():.0f}%" for n in res] for j, c in ((0, "人數檢查"), (1, "前期單數平衡"))], ["", *res]))
print("[挖掉門檻附近的人再估] 平均、區間命中；真值 1.10")
names = ["全部，±80", "挖掉 295–305，±120", "挖掉 270–320，±120"]
print(txt.table([[c] + [f"{res[n][:, 2 + 2 * j].mean():.2f}、{100 * res[n][:, 3 + 2 * j].mean():.0f}%" for n in res] for j, c in enumerate(names)], ["", *res]))
