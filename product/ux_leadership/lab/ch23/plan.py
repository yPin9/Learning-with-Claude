"""BL-10 讓別人變便宜，要便宜多少才划算？以及固定配額多久還得完。假設值都標在輸出裡。"""
import math
from interest import DEBT, days

LINKED = ["BL-02", "BL-03", "BL-08", "BL-13"]  # 改訂房頁欄位、訊息、鍵盤與按鈕狀態的四張
S = sum(map(days, LINKED))
print(f"[BL-10] 會因此變便宜的 {'、'.join(LINKED)}，合計 {S} 人日")
print("  這四張便宜幾成（假設）   省下    整包 20 人日    先切 5 人日（假設）")
for d in (.2, .3, .5, .7):
    save = S * d
    print(f"  {d:>14.0%}          {save:>4.0f} 人日   {save - days('BL-10'):>+5.0f}           {save - 5:>+5.0f}")

debt = sum(days(b) for b in DEBT)
print(f"[配額] UX 債本金 {debt} 人日，一季 30 人日；幾季還完？（— ＝ 永遠還不完）")
print("  每季保留      每季新增 0 人日   3 人日   6 人日（假設）")
for q in (.1, .2, .4, .6):
    cell = [f"{math.ceil(debt / (30 * q - new))} 季" if 30 * q > new else "—" for new in (0, 3, 6)]
    print(f"  {q:>4.0%}＝{30 * q:>2.0f} 人日   {cell[0]:>10}   {cell[1]:>8}   {cell[2]:>6}")
