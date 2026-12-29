"""影響模型事後挑：沒有效果時，五種形狀挑一個顯著的；降價日期也讓資料挑。"""
from common import CUT, PHI, SHOCK, WEEKS, ar1, ar_fit, design, np, sim, txt, world

E = ar1(np.random.default_rng(37), PHI, SHOCK, 1000, WEEKS)
NAMES = dict(level="一次跳上去", slope="每週多一點", both="跳上去再慢慢變", ramp="八週內漸漸到位", pulse="只有頭八週有效")
z = lambda y, X: (lambda f: f[0][6] / f[1][6])(ar_fit(y, X))
Z = {k: np.array([z(e, design(shape=k)) for e in E]) for k in NAMES}
print("[沒有效果時] 1,000 條，95% 區間不含 0 的比例")
for k, v in NAMES.items():
    print(f"  {txt.pad(v, 16)}{sim.rate(np.abs(Z[k]) > 1.96)[0]:.0%}")
print(f"  五種都試，報其中最顯著的  {np.mean(np.max(np.abs(list(Z.values())), axis=0) > 1.96):.0%}")
dates = [design(cut=c, shape="level") for c in range(70, 91, 2)]
W = np.array([max(abs(z(e, X)) for X in dates) for e in E[:500]])
print(f"  形狀固定，生效日在第 70～90 週之間挑  {np.mean(W > 1.96):.0%}")
y = world.fee_change()[0].y.to_numpy()
print("[同一份降價資料，換形狀] 40 週平均多幾千單")
rows = []
for k, v in NAMES.items():
    X = design(shape=k)
    b, se, *_ = ar_fit(y, X)
    avg = X[CUT:, 6:].mean(0)
    b0, s0 = b[6:] @ avg, se[6] * abs(avg[0])
    rows.append([v, f"{b0:+.1f}", f"{b0 - 1.96 * s0:+.1f}～{b0 + 1.96 * s0:+.1f}"])
print(txt.table(rows, ["形狀", "估計", "95% 區間"]))
