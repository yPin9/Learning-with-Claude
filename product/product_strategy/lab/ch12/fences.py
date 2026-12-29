"""5 店這道柵欄：價錢在哪裡跳、誰站在錯的那一邊、每店成本差多少。"""
import sys
from pathlib import Path
LAB = Path(__file__).resolve().parents[1]; sys.path[:0] = [str(LAB), str(LAB / "ch07")]
from pslib import data
from pslib.fmt import table
from stores import LIST, live

print("[同一家公司，店數不同時每月付多少] 牌價，沒有出勤")
table([[n, f"{n * LIST['入門']:,}", f"{n * LIST['標準']:,}", f"{n * LIST['連鎖']:,}" if n >= 5 else "不能買", ("" if n < 5 else f"{n * (LIST['連鎖'] - LIST['標準']):+,}")] for n in (3, 4, 5, 6, 10, 18)], ["店數", "入門", "標準", "連鎖", "連鎖比標準"])
L = live(); odd = L[(L.now >= 5) & (L.plan != "連鎖") & (L.industry != "診所")]
if odd.empty: sys.exit("沒有客戶站在柵欄另一邊，這一段的結論不成立")
std, ent = odd[odd.plan == "標準"], odd[odd.plan == "入門"]
move = lambda g: (LIST["連鎖"] * g.now + 300 * g.att * g.now).sum() - g.mrr.sum()
print(f"[長大之後沒有換方案的] {len(odd)} 家現在 5 店以上：標準 {len(std)} 家，改連鎖每月合計 {move(std):+,.0f} 元；入門 {len(ent)} 家，改連鎖 {move(ent):+,.0f} 元")
print("[一家店一個月的服務成本] 每家客戶的假設 ÷ 平均店數"); g = L.groupby("segment").agg(n=("now", "size"), st=("now", "sum"), mrr=("mrr", "sum"))
table([[s, f"{data.SERVICE[s]:,}", f"{g.st[s] / g.n[s]:.1f}", f"{data.SERVICE[s] * g.n[s] / g.st[s]:.0f}", f"{g.mrr[s] / g.st[s]:,.0f}"] for s in data.SEGMENTS], ["", "每家客戶", "平均店數", "每店", "每店月費"])
