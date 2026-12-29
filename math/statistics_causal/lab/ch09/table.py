"""一千個點子的計數表：顯著的裡面，有幾成其實沒用。"""
import numpy as np

from common import Z, ideas, shift, sim, two_sided, txt

a, b, c, d = ideas(0.10, 0.80)
print("[一千個點子] 一成真的有用、檢定力 80%、門檻 0.05")
print(txt.table([["真的有用", f"{a:.0f}", f"{b:.0f}", f"{a + b:.0f}"], ["沒有用", f"{c:.0f}", f"{d:.0f}", f"{c + d:.0f}"], ["合計", f"{a + c:.0f}", f"{b + d:.0f}", "1,000"]],
                ["", "p < 0.05", "p ≥ 0.05", "合計"]))
print(f"  P(顯著 | 沒用) ＝ {c:.0f} ÷ {c + d:.0f} ＝ {100 * c / (c + d):.0f}%　　P(沒用 | 顯著) ＝ {c:.0f} ÷ {a + c:.0f} ＝ {100 * c / (a + c):.0f}%")
print("[顯著的裡面，沒用的占幾成]")
rows = []
for base in (0.01, 0.10, 1 / 3, 0.50):
    row = [f"{100 * base:.0f}%"]
    for pw in (0.2, 0.5, 0.8, 0.95):
        a, b, c, d = ideas(base, pw)
        row.append(f"{100 * c / (a + c):.0f}%")
    rows.append(row)
print(txt.table(rows, ["點子有用的比例", "檢定力 20%", "50%", "80%", "95%"]))
g, R = sim.rng(5), 4_000_000
good = g.random(R) < 0.10
p = two_sided(g.normal(size=R) + good * shift(0.80))
print(f"[模擬核對] 一成有用、檢定力 80%：顯著的裡面 {100 * (~good[p < 0.05]).mean():.1f}% 沒用")
print("[剛好 p ≈ 0.03 的那些] 一樣是一成有用")
rows = []
for pw in (0.2, 0.5, 0.8, 0.99):
    p = two_sided(g.normal(size=R) + good * shift(pw))
    m = np.abs(p - 0.03) < 0.003
    rows.append([f"{100 * pw:.0f}%", f"{m.sum():,}", f"{100 * (~good[m]).mean():.0f}%"])
print(txt.table(rows, ["檢定力", "有幾個", "沒用的占"]))
