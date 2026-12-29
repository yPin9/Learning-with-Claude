"""門檻往哪裡放：詐欺分數、兩種錯的成本。"""
import numpy as np
from scipy import stats

from common import BASE, txt

LOSS, HASSLE = 600, 200  # 漏掉一單詐欺賠 600；錯擋一單正常的賠 200（虛構）
GAP = stats.norm.ppf(0.97) + stats.norm.ppf(0.92)  # 正常單的分數 ~ N(0,1)，詐欺單 ~ N(GAP,1)，門檻 1.88 時正好是 92%／3%
rows = []
for cut in (1.0, 1.5, stats.norm.ppf(0.97), 2.5, 3.0, 3.5, 4.5):
    hit, false = stats.norm.sf(cut - GAP), stats.norm.sf(cut)
    a, b = 100_000 * BASE * hit, 100_000 * (1 - BASE) * false
    rows.append([f"{cut:.2f}", f"{100 * hit:.0f}%", f"{100 * false:.2f}%", f"{a:,.0f}", f"{b:,.0f}", f"{100 * a / (a + b):.0f}%",
                 f"{((400 - a) * LOSS + b * HASSLE) / 10_000:.1f}"])
print(txt.table(rows, ["門檻", "命中率", "誤響率", "擋對", "擋錯", "響了是詐欺", "損失（萬元）"]))
print(f"  完全不擋：{400 * LOSS / 10_000:.1f} 萬元")
grid = np.linspace(0, 6, 6001)
cost = 400 * stats.norm.cdf(grid - GAP) * LOSS + 99_600 * stats.norm.sf(grid) * HASSLE
c = grid[cost.argmin()]
f1, f0 = BASE * stats.norm.pdf(c - GAP), (1 - BASE) * stats.norm.pdf(c)
print(f"  損失最小的門檻 {c:.2f}，損失 {cost.min() / 10_000:.1f} 萬元；分數剛好在門檻上的單，是詐欺的機率 {100 * f1 / (f1 + f0):.0f}%")
print(f"  打平點 {HASSLE} ÷ ({HASSLE} ＋ {LOSS}) = {100 * HASSLE / (HASSLE + LOSS):.0f}%")
