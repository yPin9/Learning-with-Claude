"""四個決定各動一點，每月差多少錢、碰到幾家客戶。假設沒有人因此離開，所以每個數字都是上限。"""
import sys
from pathlib import Path
LAB = Path(__file__).resolve().parents[1]; sys.path[:0] = [str(LAB), str(LAB / "ch07")]
from pslib import data
from pslib.fmt import table, wan
from stores import ATT, LIST, live

L = live(); L["list"] = L.plan.map(LIST); cut = L.list * L.discount * L.now; u = data.load("ai_usage"); u = u[u.month == data.LAST].set_index("customer_id").requests
ch = L[(L.segment == "連鎖") & L.index.isin(u.index)]; over = (u[ch.index] - 60 * ch.now).clip(lower=0); ai = ch.now.sum() * 200 + over.sum() * 5
if cut.sum() <= 0 or ch.empty: sys.exit("沒有折扣或沒有 AI 用量，比較不了")
per = (L.mrr - ATT * L.att * L.now).sum() / (L.staff / L.stores * L.now).sum()
rows = [["價格水準：牌價全面 +5%", wan((L.list * (1 - L.discount) * L.now).sum() * .05, 1), len(L), "難；舊客戶會記得"],
        ["折扣：現有折扣全部收回一半", wan(cut.sum() / 2, 1), int((L.discount > 0).sum()), "只對新合約做就容易"],
        ["方案：連鎖的 AI 改成加購（Ch 22）", wan(ai, 1), len(ch), "中等；可以改回內含"],
        [f"計價單位：按店改成按人（每人 {per:.0f} 元）", "0（設計成總額不變）", len(L), "最難；每張帳單都變"]]
print("[四個決定] 每月多收，假設沒有人離開"); table(rows, ["動哪一個", "每月", "碰到幾家", "回頭容不容易"])
print(f"  現在的折扣每月讓掉 {cut.sum():,.0f} 元，占月費 {cut.sum() / L.mrr.sum():.1%}，{int((L.discount > 0).sum())} 家；其中 {cut[L.segment == '連鎖'].sum() / cut.sum():.0%} 的金額在連鎖")
