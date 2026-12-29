"""做一次整天切換的實驗，交出一份可以簽的結果：估計、區塊標準誤、排列檢定、事前的可偵測效果。"""
import numpy as np
from common import DAYS, R, T, blocks, city, est, gap, run, truth

town = city(11)
d = town[0]
a, b = blocks(np.random.default_rng(175), T)
old, new = run(town, d * a)
y = np.where(a == 1, new, old)
day = (y * d).sum(1) / d.sum(1)  # 每區每天壓成一個數字：以單數加權的平均分鐘
e = est.diff(day[a[:, 0] == 0], day[a[:, 0] == 1])
print(f"[整天一換] {R} 區 × {DAYS} 天 ＝ {R * DAYS} 個區日，新法 {a[:, 0].sum()} 個")
print(f"  新法 − 舊法 {e.est:+.2f} 分，95% 區間 {e.lo:+.2f}～{e.hi:+.2f}；真值 {truth(town):+.2f}")
g = np.random.default_rng(176)
fake = np.array([gap(y, d, np.repeat(g.permutation(a[:, 0])[:, None], T, 1)) for _ in range(500)])
print(f"  重抽 500 次籤，差距最大只有 {np.abs(fake).max():.2f} 分")
print(f"[開始之前就能算] 區日之間的標準差 {day[a[:, 0] == 0].std(ddof=1):.2f} 分，每組 280 個區日，看得到的最小差距 {est.mde(280, day[a[:, 0] == 0].std(ddof=1)):.2f} 分")
