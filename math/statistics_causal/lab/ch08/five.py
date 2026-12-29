"""五個人的樣本，3,125 種重抽全部列出來。"""
import itertools

import numpy as np

from common import txt

x = np.array([0, 120, 270, 400, 1500.0])
all_ = np.array(list(itertools.product(x, repeat=5)))
m = all_.mean(axis=1)
print(f"[樣本] 0、120、270、400、1,500：平均 {x.mean():.0f}")
print(f"[重抽] 每次有放回地抽 5 個，共 {len(m):,} 種，例如")
for i in (7, 624, 1900):
    print("  " + "、".join(f"{v:,.0f}" for v in all_[i]) + f" → 平均 {m[i]:,.0f}")
s2 = ((x - x.mean()) ** 2).mean()
print(f"[晃動] 三千多個平均的標準差 {m.std():.1f}；公式 √(Σ(x−x̄)²/n ÷ n) ＝ {np.sqrt(s2 / 5):.1f}；平常的 s/√n ＝ {x.std(ddof=1) / np.sqrt(5):.1f}")
print(f"  前兩個完全相同，和第三個差 √((n−1)/n) ＝ {np.sqrt(4 / 5):.3f} 倍（n＝5）、{np.sqrt(399 / 400):.4f} 倍（n＝400）")
med = np.median(all_, axis=1)
print("[中位數] 只會是這五個數字之一：" + "、".join(f"{v:,.0f}（{100 * (med == v).mean():.0f}%）" for v in x))
