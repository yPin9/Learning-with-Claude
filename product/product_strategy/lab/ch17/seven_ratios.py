"""同一家公司、同一份資料，七種 LTV/CAC。再把公式版和觀察版依區隔拆開。"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from pslib import cohorts, data, unit
from pslib.fmt import pct, table

c = data.customers(); A, B = "2026-01", data.LAST; m = data.mrr_matrix(); now = m[B][m[B] > 0]; new = c[c.start_month >= A]
def churn(g, start=A):                                        # 期間離開家數 ÷ 各月月初家數加總
    x = cohorts.monthly_churn(g); x = x[x.month >= start]; return x.lost.sum() / x.start.sum(), int(x.lost.sum())
full, ads, kept = unit.cac(A, B), unit.cac(A, B, items=["廣告"]), unit.spend(A, B) / int((~new.churned).sum())
h, h4, arpa = churn(c)[0], churn(c, "2026-10")[0], now.mean()
land = sum(m.loc[i, s] for i, s in zip(new.customer_id, new.start_month)) / len(new)      # 2026 新客第一個月平均付多少
snap, cost = unit.snapshot(), unit.allocate_cac(A, B); seg = {s: c[c.segment == s] for s in data.SEGMENTS}
obs = {s: unit.ltv_observed(g, snap[s]["margin"]) for s, g in seg.items()}
mix = sum(obs[s] * int((new.segment == s).sum()) for s in obs) / len(new)                 # 依 2026 新客的組成加權
f = lambda a, r, g=.85: unit.ltv_formula(a, g, r)
rows = [["1 月費 ÷ 流失率", "只算廣告", f(arpa, h, 1), ads], ["2 毛利 ÷ 流失率", "只算廣告", f(arpa, h), ads], ["3 毛利 ÷ 第四季流失率", "完整", f(arpa, h4), full],
        ["4 毛利 ÷ 全年流失率", "完整", f(arpa, h), full], ["5 同 4", "÷ 年底還在的新客", f(arpa, h), kept], ["6 新客起始月費的毛利 ÷ 流失率", "完整", f(land, h), full], ["7 只算 24 個月、折現、依新客組成", "完整", mix, full]]
if not all(x[3] > 0 for x in rows): sys.exit("獲客成本是 0，比值沒有意義")
print(f"[材料] 平均月費 {arpa:,.0f}、新客起始月費 {land:,.0f}、2026 月流失率 {pct(h)}（第四季 {pct(h4)}）、完整獲客成本 {full:,.0f}")
print("[七種比值]"); table([[a, b, f"{x:,.0f}", f"{y:,.0f}", f"{x / y:.1f}"] for a, b, x, y in rows], ["LTV 的算法", "CAC 的算法", "LTV", "CAC", "比值"])
print("[依區隔] 公式：2026 月流失率、毛利率 85%；觀察：只算 24 個月、折現、貢獻毛利"); rows = []
for s, g in seg.items():
    r, n = churn(g); x = f(snap[s]["arpa"], r); rows.append([s, n, pct(r, 2), f"{1 / r:,.0f} 個月", f"{x:,.0f}", f"{x / cost[s]:.1f}", f"{obs[s]:,.0f}", f"{obs[s] / cost[s]:.1f}"])
table(rows, ["", "離開", "月流失率", "隱含壽命", "公式 LTV", "公式比值", "觀察 LTV", "觀察比值"])
w = sum(f(snap[s]["arpa"], churn(g)[0]) * int((new.segment == s).sum()) for s, g in seg.items()) / len(new)
print(f"[同一個公式，先算再平均] 四個區隔各自代公式，再依 2026 新客家數加權：LTV {w:,.0f}，比值 {w / full:.1f}；先平均再代公式是 {f(arpa, h) / full:.1f}")
