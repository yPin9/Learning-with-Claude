"""效果差異越大，Neyman 標準誤越保守。平均效果固定，只改每個人差多少。"""
import numpy as np
from common import complete, diff, neyman, roster, sim, txt

_, y0, _ = roster()
n, R, rows = len(y0), 4_000, []
z0 = (y0 - y0.mean()) / y0.std()
for name, eff in [("每個人都 +0.56", np.full(n, 0.56)), ("愛點的人效果大", 0.56 + 1.5 * z0),
                  ("愛點的人效果小", 0.56 - 1.5 * z0)]:
    y1 = y0 + eff
    got, se = sim.draws(lambda g, s: complete(g, *s), lambda z: np.array([diff(z, y0, y1), neyman(z, y0, y1)]), R, n, seed=2)
    rows.append([name, f"{got.std(ddof=1):.3f}", f"{np.sqrt((se ** 2).mean()):.3f}", f"{100 * np.mean(np.abs(got - 0.56) < 1.96 * se):.1f}%"])
print(txt.table(rows, ["效果長什麼樣子", "真的晃多少", "標準誤說多少", "95% 區間命中"]))
