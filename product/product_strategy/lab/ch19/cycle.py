"""係數與週期：一批起始客戶，一代帶一代，最後會有幾家。"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from pslib.fmt import table

def total(seed, k, ct, t):                                   # 每家只在一個週期後帶來 k 家，走完 t ÷ ct 代
    if ct <= 0 or k < 0: raise ValueError("週期要大於 0，係數不能是負的")
    return seed * sum(k ** n for n in range(int(t // ct) + 1))
print("[100 家起始客戶，24 個月後累計幾家] 沒有人離開、市場無限大"); CT = (1, 3, 6, 12)
table([[f"係數 {k}", *[f"{total(100, k, ct, 24):,.0f}" for ct in CT], f"{100 / (1 - k):,.0f}" if k < 1 else "沒有上限"] for k in (.1, .3, .5, .8, 1.0, 1.2)],
      ["", *[f"週期 {ct} 月" for ct in CT], "永遠等下去"])
for ct in (2, 1): print(f"[對照 Skok 的例子] 10 人起始、係數 2、週期 {ct} 天，第 20 天：{total(10, 2, ct, 20):,} 人")
print("[係數小於 1 的用處：攤薄獲客成本] 買一家，附送 1 ÷ (1 − 係數) − 1 家")
table([[f"係數 {k}", f"{1 / (1 - k):.2f} 家", f"{9533 * (1 - k):,.0f} 元"] for k in (0, .1, .3, .5)], ["", "買 1 家最後得到", "自助獲客成本 9,533 元變成"])
try: total(100, .5, 0, 24)
except ValueError as e: print(f"[弄壞它] 週期填 0：{e}")
