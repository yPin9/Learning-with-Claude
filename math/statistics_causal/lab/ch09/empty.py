"""沒有效果的世界長什麼樣子，看到的差距排在哪裡。"""
import numpy as np

from common import sim, txt

n, R = 200, 200_000
g = sim.rng(1)
d = 100 * (g.binomial(n, 0.6, R) - g.binomial(n, 0.6, R)) / n
print(f"[沒有效果的世界] 兩組各 {n} 人，成功率都是 60%，重複 {R:,} 次；差距（百分點）")
print(txt.hist(d, bins=9, lo=-15.75, hi=15.75, cols=36, mark={"0": 0.01, "看到 +10": 10}, fmt="{:>+7.2f}"))
for s in (3, 5, 10, 15):
    print(f"  差 {s:>2} 個百分點以上（不分正負）：{100 * (np.abs(d) >= s - 1e-9).mean():.2f}%")
