"""假想的通路：越花越難找。平均比值、下一段的比值和總共賺多少，三個數字各說各話。"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from pslib.fmt import table

WORTH = 6                                                    # 每家一輩子留下 6 萬（接近公式版的 62,210 元）
def come(x): return 20 * (x / 10) ** .5                      # 花 x 萬來幾家：花四倍的錢，只多一倍的客戶（假設）
rows, was = [], 0
for x in (10, 40, 90, 160, 250, 360, 490, 640):
    if x <= was: sys.exit("花費要由小到大")
    seg = (come(x) - come(was)) * WORTH / (x - was); rows.append([f"{x} 萬", f"{come(x):.0f}", f"{come(x) * WORTH / x:.1f}", f"{seg:.1f}", f"{come(x) * WORTH - x:,.0f} 萬"]); was = x
print("[假想的通路] 每一列和上一列比，多花的那一段換到多少"); table(rows, ["花", "來幾家", "平均比值", "多花那一段的比值", "總共賺"])
