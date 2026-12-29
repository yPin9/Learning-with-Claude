"""年繳、小樣本的區間，以及客戶留存和收入留存。"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import numpy as np
from pslib import cohorts, data
from pslib.fmt import pct, table

c = data.customers(); one = c[(c.segment == "單店") & (c.promo == 0)]
print("[年繳和月繳] 單店，不含開年半價"); rows = []
for b in ("月繳", "年繳"):
    g = one[one.billing == b]; s = cohorts.survival(g, 13); rows.append([b, len(g), int((g.age >= 12).sum()), *[pct(s[i], 0) for i in (3, 6, 11, 12, 13)]])
table(rows, ["", "家數", "觀察到 12 月", "3 月", "6 月", "11 月", "12 月", "13 月"])

r = np.random.default_rng(16)
def ci(g, t=12, n=500):
    x = [cohorts.survival(g.iloc[r.integers(0, len(g), len(g))], t)[t] for _ in range(n)]; x = [v for v in x if v == v]
    return f"{pct(np.percentile(x, 2.5), 0)}–{pct(np.percentile(x, 97.5), 0)}"
print("[滿 12 個月還在的 95% 區間] 重抽樣 500 次")
G = {**{s: c[c.segment == s] for s in data.SEGMENTS}, "5–6 店的 6 家": c[(c.industry != "診所") & c.stores.between(5, 6)]}
table([[n, len(g), int((g.churned & (g.age <= 12)).sum()), pct(cohorts.survival(g, 12)[12], 0), ci(g)] for n, g in G.items()], ["", "家數", "離開", "估計", "區間"])

m = data.mrr_matrix(); print("[2025-12 的客戶，一年後] 家數和收入各剩多少"); rows = []
for n, ids in [("全公司", c.customer_id), *[(s, c[c.segment == s].customer_id) for s in data.SEGMENTS]]:
    x = m.loc[m.index.isin(ids)]; base = x["2025-12"] > 0; v = cohorts.revenue_retention(ids, m=m)
    rows.append([n, v["base"], pct((x.loc[base, data.LAST] > 0).mean()), pct(v["grr"]), pct(v["nrr"])])
table(rows, ["", "期初家數", "客戶留存", "收入留存（不計擴張）", "收入留存（計入擴張）"])
