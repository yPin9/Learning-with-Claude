"""過了門檻不一定有卡：有人沒啟用，沒過的人也有自己買的。落差要除以落差。"""
from common import CUT, est, np, txt, world

df, truth = world.points_gift(fuzzy=True)
x, y, d = df.points.to_numpy(), df.orders.to_numpy(), df.card.to_numpy()
rows = [(f"{a}–{a + 20} 點", 100 * d[(x >= a) & (x < a + 20)].mean()) for a in range(240, 360, 20)]
lines = txt.bars(rows, cols=30, fmt="{:.0f}%").splitlines()
print("[有卡的比例]")
print("\n".join(lines[:3] + ["  ───── 滿 300 點 ─────"] + lines[3:]))
a, b = est.rdd(y, x, CUT, 80), est.rdd(d, x, CUT, 80)
e = est.rdd(y, x, CUT, 80, d=d)
print(f"  單數的落差 {a.est:+.3f}，有卡比例的落差 {b.est:+.3f}，相除 {a.est / b.est:+.3f}")
print(f"  est.rdd(…, d=有沒有卡)  {e}")
near = np.abs(x - CUT) < 80
w = est.diff(y[near & (d == 0)], y[near & (d == 1)])
print(f"  窗子裡直接比有卡和沒卡  {w.est:+.2f}（{w.lo:.2f}～{w.hi:.2f}）；真值 {truth.open()['effect_at_cutoff']:.2f}")
r = []
for s in range(100):
    q, _ = world.points_gift(fuzzy=True, seed=3400 + s)
    v, u = est.rdd(q.orders, q.points, CUT, 80, d=q.card), est.rdd(q.orders, q.points, CUT, 80)
    r.append([v.est, v.lo <= 1.1 <= v.hi, v.se, u.se])
r = np.array(r, float).mean(0)
print(f"  換 100 份資料：相除的平均 {r[0]:.2f}、命中 {100 * r[1]:.0f}%、標準誤 {r[2]:.2f}（單看單數的落差是 {r[3]:.2f}）")
