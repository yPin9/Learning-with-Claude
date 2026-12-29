"""一個 p 值最多能把勝算乘上幾倍（Ch 2 的勝算形式）。"""
import numpy as np
from scipy import stats

from common import txt

rows = []
for p in (0.05, 0.03, 0.01, 0.005, 0.001):
    z = stats.norm.isf(p / 2)
    best = stats.norm.pdf(0) / (2 * stats.norm.pdf(z))  # 對「有效」最有利的情況：真正的效果剛好等於看到的
    row = [f"{p:g}", f"{z:.2f}", f"{best:.1f}"]
    for base in (0.10, 1 / 3, 0.50):
        odds = base / (1 - base) * best
        row.append(f"{100 / (1 + odds):.0f}%")
    rows.append(row)
print(txt.table(rows, ["p 值", "z", "勝算最多乘", "原本一成有用", "三分之一", "一半"]))
print("  後三欄：就算用最有利的假設，這個點子其實沒用的機率也至少有這麼多")
