"""進階：把資料投影到幾條慢波上，每條波給一次「平均會晃多少」的量測。"""
import numpy as np
from scipy import stats

from common import PHI, ar1, sim, txt

g, R, rows = sim.rng(5), 10_000, []
for n in (80, 400):
    nu, lag = int(0.4 * n ** (2 / 3)), 4 if n == 80 else 6
    waves = np.sqrt(2 / n) * np.cos(np.pi * np.arange(1, nu + 1)[:, None] * (np.arange(n) + 0.5) / n)
    for phi in (0.3, PHI, 0.8):
        x = ar1(g, phi, 1, R, n)
        m, u = x.mean(1), x - x.mean(1, keepdims=True)
        nw = (u * u).sum(1) + sum(2 * (1 - j / (lag + 1)) * (u[:, j:] * u[:, :-j]).sum(1) for j in range(1, lag + 1))
        each = (x @ waves.T) ** 2                             # 每條波一個數字，平均起來就是長期變異
        cos = np.abs(m) < stats.t.ppf(0.975, nu) * np.sqrt(each.mean(1) / n)
        rows.append([f"{n} 期，φ＝{phi}", f"{100 * np.mean(np.abs(m) < 1.96 * np.sqrt(nw) / n):.0f}%", f"{nu} 條", f"{100 * cos.mean():.0f}%"])
print("[平均值的 95% 區間，命中]")
print(txt.table(rows, ["", "Newey–West", "用幾條波", "餘弦法"]))
