"""共線：用前期的單數和金額，預測這兩週的消費（一頁結帳的對照組老用戶）。"""
from common import est, np, r2, sim, solve, txt, with_const, world

c, _ = world.checkout_ab()
q = c[(c.arm == 0) & (c.new_user == 0)]
y, a, b, s = (q[k].to_numpy(float) for k in ("spend", "orders_pre", "spend_pre", "sessions_pre"))
print(f"[{len(q):,} 位老用戶] 前期單數與前期金額的相關 {np.corrcoef(a, b)[0, 1]:.2f}")
rows = []
for name, cols in (("只放單數", [a]), ("只放金額", [b]), ("兩個都放", [a, b]), ("再加造訪次數", [a, b, s])):
    f = est.ols(y, with_const(*cols))
    k = {id(v): i + 1 for i, v in enumerate(cols)}
    show = lambda v, m=1: f"{m * f.b[k[id(v)]]:+.1f} ± {m * 2 * f.se[k[id(v)]]:.1f}" if id(v) in k else "—"
    rows.append([name, show(a), show(b, 100), f"{100 * r2(y, with_const(*cols)):.1f}%"])
print(txt.table(rows, ["模型", "每多 1 單", "每多 100 元", "R²"]))
X, n = with_const(a, b / 230), 200


def once(g):
    i = g.integers(0, len(y), n)
    k = solve(y[i], X[i])
    return k[1], k[2], k[1] + k[2], solve(y[i], X[i][:, :2])[1]


r = sim.repeat(once, 4000, seed=21)
print(f"[每次只有 {n} 人，重做 4,000 次] 金額換成「幾個 230 元」，單位和單數接近")
for name, v in zip(("單數的係數", "金額的係數", "兩個係數相加", "只放單數時的係數"), r.T):
    print(f"  {txt.pad(name, 18)}平均 {v.mean():+6.1f}  晃動 {v.std():5.1f}  算出負數的比例 {np.mean(v < 0):.0%}")
print(f"  兩個係數之間的相關 {np.corrcoef(r[:, 0], r[:, 1])[0, 1]:+.2f}")
print("[前四次長這樣]")
for i in range(4):
    print(f"  第 {i + 1} 次  單數 {r[i, 0]:+6.1f}  金額 {r[i, 1]:+6.1f}  相加 {r[i, 2]:+6.1f}")
