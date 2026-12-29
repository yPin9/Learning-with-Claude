"""扣多少才對：θ 從 0 掃到 1.5。"""
import numpy as np
from common import txt, world

df, _ = world.checkout_ab()
y, x = df.orders.to_numpy(float), df.orders_pre.to_numpy(float)
C = np.cov(y, x)
best, rho = C[0, 1] / C[1, 1], np.corrcoef(y, x)[0, 1]
print(f"[四個人] 前期平均 {x.mean():.2f} 單，θ ＝ {best:.3f}")
pick = [int(np.flatnonzero((x == a) & (y == b))[0]) for a, b in ((0, 0), (1, 1), (5, 3), (9, 5))]
print(txt.table([[f"#{i}", f"{x[i]:.0f}", f"{y[i]:.0f}", f"{best * (x[i] - x.mean()):+.2f}", f"{y[i] - best * (x[i] - x.mean()):.2f}"] for i in pick],
                ["使用者", "前期單數", "實驗期單數", "前期說得出來的", "扣掉之後"]))
print("[扣掉 θ 倍的前期單數之後，剩下的變異]")
grid = [0, 0.1, 0.2, best, 0.4, 0.5, 0.6, 0.75, 1.0]
print(txt.bars([(f"θ={t:.2f}" + (" 最低" if t == best else ""), np.var(y - t * x, ddof=1)) for t in grid], cols=30))
print(f"  相關係數 ρ ＝ {rho:.3f}，1 − ρ² ＝ {1 - rho ** 2:.3f}；最低點 ÷ 原來 ＝ {np.var(y - best * x, ddof=1) / y.var(ddof=1):.3f}")
