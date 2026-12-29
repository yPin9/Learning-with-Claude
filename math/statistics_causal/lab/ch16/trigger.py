"""觸發分析：只看可能受影響的人。條件對兩組一視同仁才可以。"""
import numpy as np
from common import est, heads, sim, txt

N, R = 40_000, 1_000


def once(g):
    lam = g.gamma(1.2, 1.2, N)  # 這個人兩週會走到結帳頁幾次
    arm = g.integers(0, 2, N)
    reach = g.random(N) < 1 - np.exp(-0.18 * lam)  # 走到「折扣欄」的人，和分組無關
    y = g.poisson(1 + lam) + g.poisson(0.20, N) * (reach & (arm == 1))  # 只有看到新折扣欄的人多買
    used = reach & (g.random(N) < np.clip(0.35 + 0.10 * lam, 0, .95))  # 舊版要「用了」折扣才有記錄
    seen = np.where(arm == 1, reach, used)
    out = []
    for m in (np.ones(N, bool), reach, seen):
        e = est.diff(y[m & (arm == 0)], y[m & (arm == 1)])
        out += [m.mean(), e.est, e.se, e.p < .05, est.srm(heads(arm[m])) < .001]
    return out


r = sim.repeat(once, R, seed=17).mean(0).reshape(3, 5)
print(f"[重做 {R:,} 次] 看到新折扣欄的人，真正多 0.20 單；沒看到的人是 0")
print(txt.table([[k, f"{100 * a:.0f}%", f"{b:+.3f}", f"{c:.3f}", f"{100 * p:.0f}%", f"{100 * s:.0f}%"] for k, (a, b, c, p, s) in
                 zip(("全部的人", "兩組都記「走到折扣欄」", "新版記看到、舊版記使用"), r)], ["分析哪些人", "占全部", "估計", "標準誤", "p < 0.05", "SRM 響"]))
print(f"  換回全部的人：{r[1, 1]:.3f} × {r[1, 0]:.3f} ＝ {r[1, 1] * r[1, 0]:+.3f}")
