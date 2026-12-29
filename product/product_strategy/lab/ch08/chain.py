"""一家 31 店的連鎖：誰得到、誰付錢、還差多少才划算。31 店與三個週末來自 V03；時薪 400 與訓練 2 小時是假設。"""
import sys
from pathlib import Path
LAB = Path(__file__).resolve().parents[1]; sys.path[:0] = [str(LAB), str(LAB / "ch07"), str(LAB / "ch08")]
from pslib.fmt import pct, table
from value import CLAIMS, WAGE, monthly

N, LIST, ATT, HQ = 31, 1200, 300, 400           # 店數（V03）、連鎖牌價、出勤加購、總部主管時薪（假設）
fee = N * LIST; full = N * (LIST + ATT)
print(f"[業務簡報] 每店每月省 8 小時 × 250 元 × {N} 店＝{8 * 250 * N:,} 元，月費 {fee:,} 元，淨賺 {8 * 250 * N - fee:,} 元")
h = CLAIMS["連鎖"][0][0]
print(f"  換成訪談撐得住的 {h:.1f} 小時：{h * 250 * N:,.0f} 元，比月費少 {fee - h * 250 * N:,.0f} 元")

shop = [monthly("連鎖", i) * N for i in range(3)]; weekend = 3 * 2 * 8 * HQ
print(f"[誰得到、誰付錢] {N} 店，每月，元")
table([["店長的時間", "店長", *[f"{x:,.0f}" for x in shop]], ["補資料的三個週末，一年一次", "總部營運主管", "0", *[f"{weekend / 12:,.0f}"] * 2],
       ["看得到全部門市", "總部營運主管", *["沒有量過"] * 3], ["月費", "總部付", *[f"−{fee:,}"] * 3]], ["", "誰", "低", "中", "高"])
gap = fee - shop[1] - weekend / 12
print(f"[還差多少] 照中間值，每月還差 {gap:,.0f} 元；要靠總部省時間補，是每月 {gap / HQ:.0f} 小時。店長的時間不算的話，{(fee - weekend / 12) / HQ:.0f} 小時")

print(f"[只靠怕被罰] 含出勤加購一年 {full * 12:,} 元（出勤紀錄要買加購才有）")
table([[f"罰鍰 {f // 10000} 萬", pct(full * 12 / f, 0)] for f in (90_000, 450_000)], ["", "一年內被罰的機會要到"])

train = N * 2 * WAGE[1]; late = 8 / N * 2 / 12
print(f"[第一年] 訓練 {N} 位店長各 2 小時，{train:,} 元；前兩個月有 8 家沒在用（V03-A3），店長的時間價值少 {late:.1%}")
y = [x * 12 * (1 - late) - train - fee * 12 for x in shop]
print("  只算店長的時間，第一年淨值：" + "、".join(f"{a} {v / 1e4:,.0f} 萬" for a, v in zip("低中高", y)))
if not shop[0] < shop[1] < shop[2]: sys.exit("低中高的順序錯了，檢查假設")
