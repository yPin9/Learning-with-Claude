"""四個區隔並排，再拿別的切法來比，最後檢查「5 店」這條線站不站得住。"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import pandas as pd
from pslib import cohorts, data, unit
from pslib.fmt import pct, table

c = data.customers(); km = lambda g, t=12: cohorts.survival(g, t)[t]
snap = unit.snapshot(); cac = unit.allocate_cac("2026-01", data.LAST); n26 = c[c.start_month >= "2026-01"].segment.value_counts()
total = sum(cac[k] * n26[k] for k in cac); rows = []
for k in data.SEGMENTS:
    g = c[c.segment == k]; s = cohorts.survival(g, 24); r = cohorts.revenue_retention(g.customer_id)
    rows.append([k, len(g), snap[k]["n"], f"{snap[k]['arpa']:,.0f}", f"{pct(s[12])}（{(g.age >= 12).sum()}）", f"{pct(s[24])}（{(g.age >= 24).sum()}）",
                 pct(r["nrr"]), f"{cac[k]:,.0f}", pct(cac[k] * n26[k] / total)])
print("[四個區隔] 括號是真的觀察到那個月份的家數"); table(rows, ["", "累計", "現有", "平均月費", "滿 12 月還在", "滿 24 月還在", "NRR", "每家獲客成本", "占獲客支出"])

c["人數"] = pd.cut(c.staff, [0, 5, 9, 15, 30, 9999], labels=["5 人以下", "6–9 人", "10–15 人", "16–30 人", "31 人以上"]).astype(str)
print("[換一種切法] 滿 12 個月還在，每一群")
for name, col in [("付款方式", "billing"), ("方案", "plan"), ("通路", "channel"), ("員工人數", "人數"), ("四個區隔", "segment")]:
    x = {k: (km(g), len(g)) for k, g in c.groupby(col)}; v = [a for a, _ in x.values()]
    print(f"  {name}：最低與最高差 {(max(v) - min(v)) * 100:.0f} 個百分點｜" + "、".join(f"{k} {pct(a, 0)}（{n}）" for k, (a, n) in sorted(x.items(), key=lambda y: y[1][0])))

small = c[(c.stores == 1) & (c.staff <= 9)]; a, b = small[small.industry == "診所"], small[small.industry != "診所"]
print(f"[同樣是一家店、9 人以下] 診所 {pct(km(a), 0)}（{len(a)} 家）、其他行業 {pct(km(b), 0)}（{len(b)} 家）")
o = c[c.segment == "單店"]; print("[單店裡面，用人數再切] " + "、".join(f"{k} {pct(km(g), 0)}（{len(g)}）" for k, g in sorted(o.groupby("人數"), key=lambda y: y[1].staff.min()) if len(g) >= 20))
print("[5 店這條線] 非診所，依簽約店數")
table([[f"{lo} 店以上" if hi == 99 else f"{lo} 店" if lo == hi else f"{lo}–{hi} 店", len(g), int((g.age >= 12).sum()), pct(km(g), 0)] for lo, hi in [(2, 3), (4, 4), (5, 6), (7, 10), (11, 99)]
       for g in [c[(c.industry != "診所") & c.stores.between(lo, hi)]]], ["", "累計", "觀察滿 12 月", "滿 12 月還在"])
