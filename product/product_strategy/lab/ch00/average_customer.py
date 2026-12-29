"""「平均客戶」長什麼樣子？去找找看有沒有這種客戶。"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from pslib import data
from pslib.fmt import bar, pad, pct

m = data.mrr_matrix()[data.LAST]; m = m[m > 0]; avg = m.mean()
print(f"[平均客戶] {len(m)} 家，合計 {m.sum():,.0f} 元，平均每家每月 {avg:,.0f} 元，中位數 {m.median():,.0f} 元")
near = m[(m > avg * .9) & (m < avg * 1.1)]
print(f"  月費落在平均值上下一成的有 {len(near)} 家，占 {pct(len(near) / len(m))}")
print("[分布] 每家每月付多少")
edges = [0, 1000, 2000, 4000, 8000, 16000, 10**9]; names = ["不到 1,000", "1,000–1,999", "2,000–3,999", "4,000–7,999", "8,000–15,999", "16,000 以上"]
n = [m[(m >= a) & (m < b)] for a, b in zip(edges, edges[1:])]
for k, g in zip(names, n):
    print(f"  {pad(k, 13, right=False)} {len(g):>4} 家 {pad(bar(len(g), 500), 30, right=False)} 占收入 {pct(g.sum() / m.sum())}")
assert sum(map(len, n)) == len(m)
