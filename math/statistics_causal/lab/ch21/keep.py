"""留著共線的變數，還是刪掉？四種變數，放或不放？真正的效果都是 0.5。"""
from common import est, np, sim, solve, txt, with_const


def trial(rho, n, b_u, reps, seed):
    """D 和 U 相關 rho。回傳（放 U、不放 U）的估計與區間是否命中 0.5。"""
    def once(g):
        u = g.normal(size=n)
        d = rho * u + np.sqrt(1 - rho ** 2) * g.normal(size=n)
        y = 0.5 * d + b_u * u + g.normal(size=n)
        out = []
        for X in (with_const(d, u), with_const(d)):
            e = est.ols(y, X, "iid").at(1)
            out += [e.est, e.lo <= 0.5 <= e.hi]
        return out
    return sim.repeat(once, reps, seed)


rows = []
for n in (50, 200, 1000, 5000):
    r = trial(0.95, n, 0.5, 2000, n)
    for name, e, h in (("留著", r[:, 0], r[:, 1]), ("刪掉", r[:, 2], r[:, 3])):
        s = sim.score(e, 0.5)
        rows.append([f"{n:,}", name, f"{s['bias']:+.2f}", f"{s['sd']:.2f}", f"{s['rmse']:.2f}", f"{h.mean():.0%}"])
print("[D 與 U 相關 0.95，VIF 10.3；U 真的影響 Y] 各 2,000 次")
print(txt.table(rows, ["n", "U", "偏誤", "晃動", "典型誤差", "區間命中"]))
print("[四種變數] n＝500，各 4,000 次")
rows = []
for i, (name, rho, b) in enumerate((("和 D 有關、影響 Y", 0.6, 0.5), ("和 D 無關、影響 Y", 0.0, 1.5), ("和 D 有關、不影響 Y", 0.8, 0.0), ("都無關", 0.0, 0.0))):
    r = trial(rho, 500, b, 4000, 100 + i)
    a, c = sim.score(r[:, 0], 0.5), sim.score(r[:, 2], 0.5)
    rows.append([name, f"{c['bias']:+.3f}", f"{c['sd']:.3f}", f"{a['bias']:+.3f}", f"{a['sd']:.3f}"])
print(txt.table(rows, ["", "不放：偏誤", "晃動", "放：偏誤", "晃動"]))
