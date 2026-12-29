"""兩群的比較：對數秩檢定、自己寫的 Cox、分段檢查、受限平均。--wrong：風險集合算成全部的人，核對會變紅。"""
import sys

from statsmodels.duration.hazard_regression import PHReg
from statsmodels.duration.survfunc import survdiff

import common
from common import NEVER, at, churn, est, median, np, rmst, show, txt, world

if "--wrong" in sys.argv:
    real = common.risk_counts
    common.risk_counts = lambda t, e, since: (np.full(int(e.sum()), np.sum(since < 0)), np.full(int(e.sum()), np.sum(since > 0)), real(t, e, since)[2])
t, e, inv, truth = churn()
since = np.where(inv == 1, -1.0, NEVER)
n1, n0, d1 = common.risk_counts(t, e, since)
want, var = n1 / (n1 + n0), n1 * n0 / (n1 + n0) ** 2
chi = (d1 - want).sum() ** 2 / var.sum()
print(f"[對數秩] 首月 1 元的人實際退 {d1.sum():,} 位；如果兩群一樣，應該退 {want.sum():,.0f} 位；卡方 {chi:.0f}")
b, se = common.cox_two(t, e, since)
f = est.cox(t, e, inv)
p = PHReg(t, inv[:, None], e, ties="breslow").fit()
same = np.allclose([b, se], [f.b[0], f.se[0]], atol=2e-3) and np.allclose([f.b[0], f.se[0]], [p.params[0], p.bse[0]], atol=1e-6)
print(f"[Cox] 自己寫的 {show(b, se)}；est.cox {show(f.b[0], f.se[0])}；和 statsmodels 核對：{'一致' if same else '不符'}")
df = world.card_churn()[0]
g = est.cox(t, e, df[["invite", "orders_pre"]])
print(f"  加上辦卡前的單數：首月 1 元 {show(g.b[0], g.se[0])}、每多 1 單 {np.exp(g.b[1]):.3f}；真值 {truth['hr_invite']}、{truth['hr_per_order']:.3f}")
s0, s1 = (at([1, 3, 6, 12], t[inv == k], e[inv == k])[0] for k in (0, 1))
print("[風險比不是倍數] 用自己來的那群，推首月 1 元的那群")
print(txt.table([[f"{m} 個月", f"{a:.3f}", f"{a ** np.exp(b):.3f}", f"{c:.3f}", f"{100 * (c - a):+.0f} 點"] for m, a, c in zip((1, 3, 6, 12), s0, s1)], ["", "自己來的 S", "S 的 HR 次方", "首月 1 元實際", "差距"]))
rows = []
for lo, hi in ((0, 1), (1, 3), (3, 6), (6, 18)):
    k = t > lo
    c = est.cox(np.minimum(t, hi)[k], (e * (t <= hi))[k], inv[k])
    rows.append([f"{lo}～{hi} 個月", f"{k.sum():,}", f"{(e * (t <= hi))[k].sum()}", show(c.b[0], c.se[0])])
print("[分段看] 每一段只用撐到段首的人")
print(txt.table(rows, ["", "人數", "退訂", "風險比"]))
(a0, v0), (a1, v1) = (rmst(t[inv == k], e[inv == k], 12) for k in (0, 1))
d = est.wrap(a1 - a0, np.hypot(v0, v1))
life = np.minimum(truth.hidden.life.to_numpy(), 12)
print(f"[頭 12 個月平均訂幾個月] 自己來的 {a0:.2f}、首月 1 元 {a1:.2f}，差 {d.est:+.2f}（{d.lo:+.2f}～{d.hi:+.2f}）；真值差 {life[inv == 1].mean() - life[inv == 0].mean():+.2f}")
print(f"  中位數：自己來的 {median(t[inv == 0], e[inv == 0]):.1f}、首月 1 元 {median(t[inv == 1], e[inv == 1]):.1f}")
sys.exit(0 if same else 1)
