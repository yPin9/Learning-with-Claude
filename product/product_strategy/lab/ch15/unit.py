"""四個區隔的單位經濟：一家客戶每月留下多少、多久把獲客成本賺回來。"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import numpy as np
from pslib import cohorts, data, unit
from pslib.fmt import table

c = data.customers(); snap = unit.snapshot(); A, B = "2026-01", data.LAST; cac = unit.allocate_cac(A, B)
mon = lambda x: "60 個月內回不來" if x is None else f"{x} 個月"
print("[一家客戶一個月] 元；服務成本是案例假設")
table([[k, f"{v['arpa']:,.0f}", f"−{v['arpa'] * data.PAY_RATE:,.0f}", f"−{data.SERVICE[k]:,}", f"{v['margin']:,.0f}", f"{v['margin'] / v['arpa']:.0%}"] for k in data.SEGMENTS for v in [snap[k]]],
      ["", "平均月費", "手續費", "服務成本", "貢獻毛利", "占月費"])

surv = {k: cohorts.survival(c[c.segment == k], 36) for k in data.SEGMENTS}
print("[多久回本] 獲客成本是 2026 年的完整成本")
table([[k, f"{cac[k]:,.0f}", mon(unit.payback(cac[k], snap[k]["margin"])), mon(unit.payback(cac[k], snap[k]["margin"], surv[k])), f"{unit.ltv_observed(c[c.segment == k], snap[k]['margin']):,.0f}"] for k in data.SEGMENTS],
      ["", "獲客成本", "假設沒人離開", "把離開的算進去", "24 個月毛利（折現）"])

e = data.load("mrr_events"); new = c[c.start_month >= A]; first = e[e.type == "new"].set_index("customer_id").mrr_delta
land = {k: float(first.loc[new[new.segment == k].customer_id].mean()) for k in data.SEGMENTS}
print("[換成新客戶真正付的第一個月] 上表的月費是現有客戶的平均，裡面有很多加過店的老客戶")
table([[k, f"{snap[k]['arpa']:,.0f}", f"{land[k]:,.0f}", mon(unit.payback(cac[k], snap[k]["margin"], surv[k])), mon(unit.payback(cac[k], unit.margin(land[k], k), surv[k]))] for k in data.SEGMENTS],
      ["", "現有客戶平均", "2026 新客起始", "用前者回本", "用後者回本"])

g = c[c.segment == "連鎖"]; m = data.mrr_matrix().loc[g.customer_id].to_numpy(); s = g.start_i.to_numpy(); got = 0.0
for t in range(25):                                         # 新連鎖從起始月費出發，之後照過去連鎖的平均路徑（含加店與離開）走
    ok = s + t < len(data.MONTHS); now, was = m[ok, s[ok] + t], m[ok, s[ok]]
    got += land["連鎖"] * now.sum() / was.sum() * (1 - data.PAY_RATE) - data.SERVICE["連鎖"] * (now > 0).mean()
    if got >= cac["連鎖"]: break
else: sys.exit("24 個月內回不了本")
print(f"  連鎖第三種算法：起始 {land['連鎖']:,.0f} 元，之後照過去連鎖客戶的平均路徑加店與離開 → {t + 1} 個月；第 {t + 1} 個月的路徑由 {int(ok.sum())} 家撐著")
d = data.load("deals"); w = d[(d.result == "贏") & (d.close_month >= A)]; idx = {x: i for i, x in enumerate(data.MONTHS)}
print(f"  而且這是從簽約起算：2026 年談成的 {len(w)} 筆，從開始談到簽約平均 {np.mean([idx[b] - idx[a] for a, b in zip(w.open_month, w.close_month)]):.1f} 個月")
