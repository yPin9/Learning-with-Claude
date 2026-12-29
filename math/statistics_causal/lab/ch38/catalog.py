"""實驗目錄：上線的那些，報告上的效果加起來，和真正得到的差多少。"""
import numpy as np
from xp import sim, txt

YEARS, N, SE = 4_000, 40, 0.37  # 一年 40 個實驗；標準誤和一頁結帳那次一樣


def world_a(g, shape):
    """多數點子只有一點點影響，好壞都有。"""
    return g.normal(0, 0.45, shape)


def world_b(g, shape):
    """九成點子幾乎沒差，一成真的有用。"""
    return np.where(g.random(shape) < 0.1, g.normal(1.2, 0.3, shape), g.normal(0, 0.05, shape))


g = sim.rng(382)
for name, make in (("好壞都有一點", world_a), ("九成沒差、一成有用", world_b)):
    real = make(g, (YEARS, N))
    seen = real + g.normal(0, SE, real.shape)
    ship = seen > 1.96 * SE
    B = np.maximum(seen.var(axis=1, ddof=1, keepdims=True) - SE ** 2, 0)  # 只用當年的目錄估「點子之間差多少」
    keep, mid = B / (B + SE ** 2), seen.mean(axis=1, keepdims=True)
    fixed = mid + keep * (seen - mid)
    only = np.where(ship, seen, np.nan)
    say, got, fix = (seen * ship).sum(1), (real * ship).sum(1), (fixed * ship).sum(1)
    print(f"[{name}] 模擬 {YEARS:,} 年，每年 {N} 個實驗")
    print(txt.table([["一年上線幾個", f"{ship.sum(1).mean():.1f}"], ["報告上的效果加總（百分點）", f"{say.mean():+.2f}"], ["真正得到的", f"{got.mean():+.2f}"],
                     ["用整本目錄收縮之後", f"{fix.mean():+.2f}"], ["上線的裡面，其實沒幫助（≤ 0.1）", f"{100 * (ship & (real <= .1)).sum() / ship.sum():.0f}%"],
                     ["單一年的誤差（RMSE）：照報告", f"{np.sqrt(np.mean((say - got) ** 2)):.2f}"], ["單一年的誤差（RMSE）：收縮後", f"{np.sqrt(np.mean((fix - got) ** 2)):.2f}"]]))
