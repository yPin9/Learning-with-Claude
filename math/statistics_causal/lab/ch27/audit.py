"""什麼時候不要收：混進十家真的很糟的店，看誰找得到；以及收縮怎麼對待一家特別的店。"""
import numpy as np

from common import est, load, sim, stats, txt, worst

ps, ns = (0.13, 0.25, 0.50), (5, 20, 100)
a, b = 3.8, 26.4
rows = [[f"{q:.0%}", *(f"{(n * q + a) / (n + a + b):.0%}" for n in ns)] for q in ps]
print("[一家店平均會被寫成多少] 往全部收，Beta(3.8, 26.4)\n" + txt.table(rows, ["真正遲到率", *(f"{n} 單" for n in ns)]))

g, out = sim.rng(8), []
for seed in range(200):
    df, p = load(7_000 + seed)
    n = df.orders.to_numpy()
    odd = g.choice(np.flatnonzero((n >= 10) & (n <= 60)), 10, replace=False)   # 十家中小型的店出了大事
    p = p.copy()
    p[odd] = 0.45
    k = g.binomial(n, p)
    a, b, post = est.beta_binom(k, n)
    low = est.wilson(k, n)[0]
    pv = stats.binom.sf(k - 1, n, k.sum() / n.sum())                            # 如果是一般店，會這麼糟或更糟的機率
    found = lambda v: np.isin(odd, worst(v, 20)).sum()
    out.append([np.median((k / n)[odd]), np.median(post[odd]), a + b, found(k / n), found(post), found(low), found(-pv), found(-stats.betabinom.sf(k - 1, n, a, b))])
v = np.mean(out, 0)
print(f"[八百家裡有十家真的是 45%，200 次] 這十家的中位數：報表 {v[0]:.0%}，收縮後 {v[1]:.0%}（行李 {v[2]:.0f} 張）")
print("  抽查名單 20 家，抓到十家裡的幾家：" + "　".join(f"{t} {x:.1f}" for t, x in zip(("報表", "收縮後", "Wilson 下界", "二項檢定", "對店家分布的意外程度"), v[3:])))
