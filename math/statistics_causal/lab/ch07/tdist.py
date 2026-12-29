"""用 s 代替 σ 要付的價錢。資料是常態的，把偏態的問題排除在外。"""
import numpy as np
from scipy import stats

from common import sim, txt

R, rows = 400_000, []
for n in (3, 5, 10, 20, 50, 200):
    g = sim.rng(n)
    r = min(R, 20_000_000 // n)
    x = g.normal(0, 1, (r, n))
    m, s = x.mean(axis=1), x.std(axis=1, ddof=1)
    known, guess = np.abs(m) * np.sqrt(n), np.abs(m) / s * np.sqrt(n)  # 離真值幾個標準誤
    rows.append([str(n), f"{100 * (known < 1.96).mean():.1f}%", f"{100 * (guess < 1.96).mean():.1f}%", f"{np.quantile(guess, 0.95):.2f}",
                 f"{stats.t.ppf(0.975, n - 1):.2f}", f"{100 * (guess < stats.t.ppf(0.975, n - 1)).mean():.1f}%"])
print(txt.table(rows, ["n", "σ 已知，1.96", "用 s，1.96", "要幾倍才 95%（模擬）", "t 表", "用 s，t 倍"]))
