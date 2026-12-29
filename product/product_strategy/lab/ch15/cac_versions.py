"""同一家公司、同一年，幾種獲客成本。最後換一種分攤規則，看誰的成本會動。"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from pslib import data, unit
from pslib.fmt import pct, table, wan

c = data.customers(); A, B = "2026-01", data.LAST; n = c[c.start_month.between(A, B)]; sp = data.load("acquisition_spend"); sp = sp[sp.month.between(A, B)]; tot = sp.amount.sum()
if n.empty or sp.empty: sys.exit("期間內沒有資料")
print(f"[2026 年的獲客支出] 合計 {wan(tot)}")
for k, v in sp.groupby("item").amount.sum().sort_values(ascending=False).items(): print(f"  {k} {wan(v)}（{pct(v / tot, 0)}）")
ads, own = unit.spend(A, B, items=["廣告"]), int((n.channel == "自助").sum()); stay = int((~n.churned).sum())
y25 = unit.spend("2025-01", "2025-12"), int(c.start_month.str.startswith("2025").sum())
print("[幾種獲客成本]")
table([["只算廣告 ÷ 全部新客", wan(ads), len(n), f"{ads / len(n):,.0f}"], ["只算廣告 ÷ 自助新客", wan(ads), own, f"{ads / own:,.0f}"], ["自助通路完整 ÷ 自助新客", wan(unit.spend(A, B, ["自助"])), own, f"{unit.cac(A, B, ['自助']):,.0f}"],
       ["全部支出 ÷ 全部新客", wan(tot), len(n), f"{tot / len(n):,.0f}"], ["全部支出 ÷ 年底還在的新客", wan(tot), stay, f"{tot / stay:,.0f}"],
       ["多花的錢 ÷ 多來的新客（比 2025）", wan(tot - y25[0]), len(n) - y25[1], f"{(tot - y25[0]) / (len(n) - y25[1]):,.0f}"]], ["算法", "分子", "分母", "元／家"])
print("[各通路完整] " + "、".join(f"{ch} {unit.cac(A, B, [ch]):,.0f}（{int((n.channel == ch).sum())} 家）" for ch in ("自助", "業務", "夥伴", "轉介")))

def by(weight, drop=()):                                     # weight(g) 回傳業務通路每家客戶的權重
    out = dict.fromkeys(data.SEGMENTS, 0.0)
    for ch, g in n.groupby("channel"):
        x = sp[(sp.channel == ch) & ~sp["item"].isin(drop)].amount.sum(); w = weight(g) if ch == "業務" else g.stores * 0 + 1
        for s, v in (x * w / w.sum()).groupby(g.segment).sum().items(): out[s] += v
    return {s: v / (n.segment == s).sum() for s, v in out.items()}
rules = {"按店數（本課口徑）": by(lambda g: g.stores), "按家數": by(lambda g: g.stores * 0 + 1), "按店數，導入改列服務成本": by(lambda g: g.stores, ["導入人員薪資"])}
ref = unit.allocate_cac(A, B)
if any(abs(rules["按店數（本課口徑）"][s] - ref[s]) > 1 for s in data.SEGMENTS): sys.exit("和共用模組對不上")
print("[業務通路的 690 萬怎麼分給區隔] 元／家"); table([[k, *[f"{v[s]:,.0f}" for s in data.SEGMENTS]] for k, v in rules.items()], ["規則", *data.SEGMENTS])
