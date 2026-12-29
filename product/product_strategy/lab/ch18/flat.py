"""留存曲線有沒有變平：看每一段還在流失多少，也看那一段有幾家撐著。另外兩種旁證：轉介、首月使用。"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from pslib import cohorts, data
from pslib.fmt import pct, table

c = data.customers(); T = (3, 6, 12, 18, 24, 30)
print("[還在的比例] 括號是走到那個月還看得到的家數"); rows = []
for s in data.SEGMENTS: g = c[c.segment == s]; v = cohorts.survival(g, 30); rows.append([s, *[f"{pct(v[t], 0)}（{int((g.age >= t).sum())}）" for t in T]])
table(rows, ["", *[f"{t} 月" for t in T]])
print("[變平了嗎] 每段平均每月走掉的比例，括號是離開家數"); rows = []
for s in data.SEGMENTS:
    g = c[c.segment == s]; r = [s]
    for a, b in ((1, 6), (7, 12), (13, 18), (19, 24), (25, 30)):
        lost = int((g.churned & g.age.between(a, b)).sum()); risk = sum(int((g.age >= t).sum()) for t in range(a, b + 1))
        r.append(f"{pct(lost / risk)}（{lost}）" if risk >= 100 else f"資料不夠（{lost}/{risk}）")
    rows.append(r)
table(rows, ["", "1–6 月", "7–12 月", "13–18 月", "19–24 月", "25–30 月"])
print("[怎麼來的] 轉介占累計客戶的比例"); print("  " + "、".join(f"{s} {pct((g.channel == '轉介').mean(), 0)}（{int((g.channel == '轉介').sum())}/{len(g)}）" for s in data.SEGMENTS for g in [c[c.segment == s]]))
u = data.load("usage_monthly").merge(c[["customer_id", "start_month", "start_i", "churn_i", "segment"]]); u = u[(u.month == u.start_month) & (u.start_i <= 29)]
u["kept"] = u.churn_i.isna() | (u.churn_i - u.start_i > 6); print("[第一個月發布了幾週班表 → 半年後還在]"); rows = []
for k, g in u.groupby("weeks_published"): one = g[g.segment == "單店"]; rows.append([f"{k} 週", len(g), pct(g.kept.mean(), 0), len(one), pct(one.kept.mean(), 0)])
table(rows, ["", "全部家數", "還在", "單店家數", "還在"])
