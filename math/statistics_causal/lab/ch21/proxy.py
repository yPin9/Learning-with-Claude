"""代理變數：前期單數是習慣的影子。記錄拉長，影子變清楚；加別的欄位，沒有用。"""
from common import SEEN, est, np, r2, sim, solve, txt, with_const, world

df, truth = world.card_observational()
lam, y, d = truth.hidden.lam.to_numpy(), df.orders.to_numpy(float), df.card.to_numpy(float)
print("[一欄一欄加]")
cols, rows = [], []
for k in [None] + SEEN + ["region"]:
    cols += [] if k is None else [est.dummies(df.region)] if k == "region" else [df[k]]
    X = with_const(d, *cols)
    e = est.ols(y, X).at(1)
    rows.append([f"＋{k}" if k else "只有卡", f"{e.est:.3f}", f"{e.lo:.2f}～{e.hi:.2f}", f"{100 * r2(y, X):.1f}%"])
print(txt.table(rows, ["", "有卡的係數", "95% 區間", "R²"]))
g = np.random.default_rng(21)
rows = []
for m in (1, 2, 4, 13, 52):
    past = (df.orders_pre + (g.poisson(lam * (m - 1)) if m > 1 else 0)) / m
    rows.append([f"{m} 個四週", f"{np.corrcoef(past, lam)[0, 1]:.2f}", f"{est.ols(y, with_const(d, past, df[SEEN[1:]])).b[1]:.2f}"])
rows.append(["真正的習慣（工廠才有）", "1.00", f"{est.ols(y, with_const(d, lam, df[SEEN[1:]])).b[1]:.2f}"])
print("[把前期單數換成更長的平均] 假設每個人的習慣一直沒變")
print(txt.table(rows, ["記錄多長", "和習慣的相關", "有卡的係數"]))
print("[人數] 短的迴歸（四欄背景）")
for n in (6_000, 60_000, 600_000):
    q, t = world.card_observational(n=n, seed=5)
    e = est.ols(q.orders, with_const(q.card, q[SEEN])).at(1)
    print(f"  {n:>7,} 人：{e.est:.2f}（{e.lo:.2f}～{e.hi:.2f}）")


def once(g, n=100_000, a=1.0, rel=0.8):
    u = g.normal(size=n)
    d = a * u + g.normal(size=n)
    y = 0.5 * d + 1.0 * u + g.normal(size=n)
    w = u + g.normal(0, np.sqrt(1 / rel - 1), n)
    return [solve(y, with_const(d))[1] - 0.5, solve(y, with_const(d, w))[1] - 0.5, solve(y, with_const(d, u))[1] - 0.5]


b = sim.repeat(once, 20, seed=3).mean(0)
print(f"[可靠度 0.8 的代理] 偏誤：什麼都不放 {b[0]:+.3f}、放代理 {b[1]:+.3f}、放本尊 {b[2]:+.3f}；公式 {0.2 / 1.2:+.3f}")
