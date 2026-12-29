"""兩群效果一模一樣，也常常一個顯著、一個不顯著。"""
import numpy as np
from common import est, sim, txt
from scipy import stats

R, z = 200_000, stats.norm.ppf(.975)
g, rows = np.random.default_rng(18), []
for power in (.3, .5, .8, .95):
    d = z + stats.norm.ppf(power)  # 每一群單獨的檢定力是 power 時，效果是幾個標準誤
    a, b = g.normal(d, 1, (2, R))
    split = (np.abs(a) > z) != (np.abs(b) > z)
    rows.append([f"{100 * power:.0f}%", f"{100 * split.mean():.0f}%", f"{100 * np.mean(np.abs(a - b) / np.sqrt(2) > z):.1f}%"])
print("[兩群的真實效果完全相同]")
print(txt.table(rows, ["每群的檢定力", "一個顯著、一個不顯著", "直接檢定差距的誤報"]))
n = 10_000
print("[同樣的人數，看主效果與看交互作用] 整體每組 1 萬人、標準差 1、整體效果 0.04")
print(txt.table([[k, f"{s:.4f}", f"{100 * (stats.norm.sf(z - v / s) + stats.norm.cdf(-z - v / s)):.0f}%"] for k, v, s in
                 (("整體效果 0.04", .04, np.sqrt(2 / n)), ("兩半的效果差 0.04", .04, np.sqrt(8 / n)), ("兩半的效果差 0.02", .02, np.sqrt(8 / n)))],
                ["想看什麼", "標準誤", "檢定力"]))
