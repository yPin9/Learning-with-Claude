"""逾時設多少：誤殺幾個正常的請求，以及下游卡住時會占住幾個 worker。

延遲分布是合成的：多數付款約 0.4 秒，少數要跑 3D 驗證或銀行比較慢。
"""
import random

from srelab.sim import pct

RATE, WORKERS, N = 20, 200, 200_000      # 每秒 20 筆付款；訂單服務 200 個 worker


def payment(rng):
    """付安一筆的秒數（虛構）：97% 走快的路，3% 走慢的路。"""
    return rng.lognormvariate(-0.92, 0.35) if rng.random() < 0.97 else rng.lognormvariate(1.1, 0.5)


rng = random.Random(22)
xs = sorted(payment(rng) for _ in range(N))
print(f"[付安平常的延遲] 合成資料 {N:,} 筆")
print("  " + "、".join(f"p{q} {pct(xs, q):.1f} 秒" for q in (50, 99, 99.9)) + f"、最長 {xs[-1]:.0f} 秒")
print(f"[逾時設多少] 每秒 {RATE} 筆付款，訂單服務有 {WORKERS} 個 worker")
print("  逾時     誤殺比例  一場賣一萬筆誤殺  付安卡死時占住的 worker")
for t in (1, 3, 5, 10, 30, None):
    killed = sum(x > t for x in xs) / N if t else 0
    held = min(WORKERS, RATE * t) if t else WORKERS
    label = f"{t:>2} 秒" if t else " 沒設"
    print(f"  {label}  {killed:9.2%}  {killed * 10_000:14,.0f}  {held:12}" + ("  全滿，別的事也做不了" if held >= WORKERS else ""))
