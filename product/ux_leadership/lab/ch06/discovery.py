"""「5 個人找到 85% 的問題」：公式、前提，以及前提不成立時會怎樣。模擬用固定種子。"""
import math
import numpy as np
rng = np.random.default_rng(6)
found = lambda p, n: 1 - (1 - p) ** n

print("[公式] 一個問題至少被看到一次的機率 1-(1-p)^n")
print("  每人遇到的機率 p   5 人   8 人  15 人   要幾人才有 85%")
for p in (0.50, 0.31, 0.15, 0.05, 0.02):
    print(f"  {p:>14.0%}  {found(p, 5):>7.0%}{found(p, 8):>7.0%}{found(p, 15):>7.0%}   {math.ceil(math.log(0.15) / math.log(1 - p)):>8}")

print("[平均會騙人] 兩個產品各有 40 個問題，平均 p 都是 31%，各測 5 人，重複 20000 次")
same = np.full(40, 0.31)
mixed = np.array([0.70] * 14 + [0.10] * 26)
for name, ps in (("每個問題都是 31%", same), ("14 個 70%、26 個 10%", mixed)):
    hit = (rng.random((20000, 5, 40)) < ps).any(axis=1).mean(axis=1)
    lo, hi = np.percentile(hit, [2.5, 97.5])
    print(f"  {name:<18} 平均 p {ps.mean():.0%}，平均找到 {hit.mean():.0%}，95% 的測試落在 {lo:.0%}～{hi:.0%}")

print("[不同的人] 只有某一群人會遇到的問題，隨機找 5 人、這群人一個都沒有的機率")
for share in (0.20, 0.05, 0.02):
    print(f"  占使用者 {share:>3.0%} 的族群：{(1 - share) ** 5:.0%}")
