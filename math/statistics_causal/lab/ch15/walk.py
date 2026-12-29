"""為什麼多看會膨脹：四條沒有效果的路徑、看幾次的誤報率、無限看下去。"""
import numpy as np
from common import est, first, paths, sim, txt

g = np.random.default_rng(15)
t = np.arange(1, 61) / 60
e, se = paths(g, 40_000, t, se=1)
z = e / se
i = np.flatnonzero((first(np.abs(z) > 1.96) > 8) & (np.abs(z[:, -1]) < 1))[0]
print("[一個沒有效果的實驗] z 值的走勢，60 次檢查；- 是 ±1.96")
print(txt.line({"-": np.full(60, 1.96), "_": np.full(60, -1.96), "*": z[i]}, rows=11, cols=60, fmt="{:>5.1f}"))
print(f"  看第 60 次：z ＝ {z[i, -1]:.2f}；途中最大 |z| ＝ {np.abs(z[i]).max():.2f}")

rows = []
for k in (1, 2, 5, 14, 50):
    look = np.arange(1, k + 1) / k
    e, se = paths(g, 100_000, look, se=1)
    p, m = sim.rate((np.abs(e / se) > 1.96).any(1))
    rows.append([f"{k}", f"{100 * p:.1f}%", f"{100 * est.crossing(look, np.full(k, 1.96)):.1f}%", f"{100 * (1 - .95 ** k):.0f}%"])
print("[沒有效果] 每次都用 1.96，至少喊一次「有差」的機會（十萬次）")
print(txt.table(rows, ["平均分布的檢查次數", "模擬", "數值積分", "若各次互不相干"]))

rows = []
for start in (.2, .02):
    row = [f"{100 * start:.0f}% 的人"]
    for k in (14, 140):
        look = np.linspace(start, 1, k)
        e, se = paths(g, 20_000, look, se=1)
        row.append(f"{100 * sim.rate((np.abs(e / se) > 1.96).any(1))[0]:.0f}%")
    rows.append(row)
print("[看得勤，還是看得早] 沒有效果，每次都用 1.96（兩萬次）")
print(txt.table(rows, ["第一次看的時候有", "共看 14 次", "共看 140 次"]))
