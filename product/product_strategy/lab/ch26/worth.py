"""POS 平台（B7）的年毛利 340 萬從哪裡來；拿掉「串了就不會走」之後，要靠多帶多少客戶來撐。"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from pslib import data, portfolio, unit
from pslib.fmt import pct, table

c = data.customers(); k = c.pos_connected_month != ""; live = c[~c.churned]; snap = unit.snapshot(); per = sum(v["margin"] * v["n"] for v in snap.values()) / sum(v["n"] for v in snap.values())
gap = c.churned[~k].mean() - c.churned[k].mean(); todo = int((live.pos_connected_month == "").sum()); claim = todo * gap * per * 12 / 1e4; b = portfolio.bets().loc["B7"]; mid = lambda x: (b[f"{x}_low"] + b[f"{x}_high"]) / 2
print(f"[試著湊出 340 萬] 還沒串的 {todo} 家 × 流失差 {gap:.1%} × 每家每月貢獻 {per:,.0f} 元 × 12 ＝ {claim:,.0f} 萬；提案寫的年毛利中間值 {mid('annual_gm'):.0f} 萬")
new = c[(c.channel == "夥伴") & (c.start_month >= "2026-01")]; n = new.segment.value_counts(); ltv = {s: unit.ltv_observed(c[c.segment == s], snap[s]["margin"]) for s in data.SEGMENTS}; cac = unit.cac("2026-01", "2026-12", ["夥伴"])
print(f"[夥伴通路 2026 年] {len(new)} 家新客，每家花 {cac:,.0f} 元"); table([[s, int(n[s]), f"{ltv[s]:,.0f}"] for s in data.SEGMENTS], ["", "家數", "24 個月的貢獻（已折現）"])
print(f"[只靠多帶客戶要帶幾家] 投入 {mid('cost'):.0f} 萬，不含之後的維護")
for name, seg in (("照去年的組成", data.SEGMENTS), ("一家連鎖都沒有", [s for s in data.SEGMENTS if s != "連鎖"])): v = sum(n[s] * ltv[s] for s in seg) / sum(n[s] for s in seg) - cac; print(f"  {name}：每家淨 {v:,.0f} 元，要多 {mid('cost') * 1e4 / v:.0f} 家")
m = data.mrr_matrix()[data.LAST].reindex(live.customer_id).to_numpy(); on = (live.pos_connected_month != "").to_numpy()
print(f"[另一邊的風險] 現在有串 POS 的 {on.sum()} 家，月費合計 {m[on].sum():,.0f} 元，占 {pct(m[on].sum() / m.sum(), 0)}；是哪一家 POS、有沒有真的在用，沒有紀錄")
