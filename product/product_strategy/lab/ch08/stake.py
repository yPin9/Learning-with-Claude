"""哪一個假設最要緊，以及最便宜的量法分不分得出來。"""
import sys
from pathlib import Path
LAB = Path(__file__).resolve().parents[1]; sys.path[:0] = [str(LAB), str(LAB / "ch07"), str(LAB / "ch08")]
import numpy as np
from pslib.fmt import table
from value import CLAIMS, REUSE, WAGE

h = CLAIMS["單店"][0]; mid = h[1] * WAGE[1] * REUSE[1]
print(f"[一次動一個] 單店，中間值 {mid:,.0f} 元")
rows = [("每週省幾分鐘 40～70", h[0] / h[1], h[2] / h[1]), ("時薪 205～350", WAGE[0] / WAGE[1], WAGE[2] / WAGE[1]), ("真的用到別處的比例 50%～100%", REUSE[0] / REUSE[1], REUSE[2] / REUSE[1])]
table([[a, f"{mid * lo:,.0f}", f"{mid * hi:,.0f}", f"{mid * (hi - lo):,.0f}"] for a, lo, hi in rows], ["", "低", "高", "差"])

rng = np.random.default_rng(8)
print("[在幾家店量前後，平均值會晃多少] 假設每家真的省 50 分鐘、店與店之間的標準差 30 分鐘")
table([[f"{n} 家", *[f"{q:.0f}" for q in np.quantile(rng.normal(50, 30, (20000, n)).mean(1), [.025, .975])]] for n in (3, 10, 30)], ["", "低", "高"])
