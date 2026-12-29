"""還完之後，等幾次真的失敗才看得出來有沒有用？拿 2026 年的恢復時間重抽。"""
import numpy as np

from interest import FAILS

if __name__ == "__main__":
    r = np.random.default_rng(32); x = np.array(FAILS, float)
    print("[什麼都沒變好，也會看到「中位數 35 分鐘以下」的機會；真的縮到三分之一，看得到的機會]")
    for n in (3, 5, 10, 20):
        m = np.median(r.choice(x, (40000, n)), axis=1); g = np.median(r.choice(x / 3, (40000, n)), axis=1)
        print(f"  {n:2d} 次失敗   沒變 {(m <= 35).mean():4.0%}   變好 {(g <= 35).mean():4.0%}")
    print(f"  派車隊一年約 {len(x)} 次失敗，一季約 {len(x) / 4:.0f} 次")
