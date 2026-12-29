"""報告三：菜單圖片延後載入，前後各一週。拿以前的每一週玩同樣的遊戲，看「前後差」平常會有多大。"""
import numpy as np
from common import sim, txt

g = sim.rng(413)
e = np.zeros(53)
for t in range(1, 53): e[t] = 0.5 * e[t - 1] + g.normal(0, 0.8)
rate = 21.0 + e                                   # 每週跳出率（%），前 52 週都沒有改東西
new = rate[51] - 0.3 - 1.0                        # 改版那一週：真的好 0.3，另外 1.0 是那週剛好
move = np.diff(rate[:52])
print(f"[報告] 改版前一週 {rate[51]:.1f}%，改版後一週 {new:.1f}%，差 {new - rate[51]:+.1f} 個百分點")
print(f"[以前沒有改東西的 {len(move)} 次換週] 跳出率變動超過 {abs(new - rate[51]):.1f} 個百分點的有 {(np.abs(move) >= abs(new - rate[51])).sum()} 次；換週變動的標準差 {move.std(ddof=1):.1f}")
print(txt.hist(move, bins=9, lo=-3, hi=3, cols=24, mark={"這一次": new - rate[51]}, fmt="{:>5.1f}"))
