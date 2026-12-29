"""四種收法套到 2026-12 的真實用量：誰會收到帳單、誰會被擋住、公司收支多少。價格都是示範用的假設。"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import numpy as np
from pslib import data
from pslib.fmt import pct, table

c = data.customers().set_index("customer_id"); m = data.mrr_matrix(); u = data.load("ai_usage"); u["cost"] = data.ai_cost(u); e = data.load("mrr_events"); att = set(e[e.cause == "加購出勤"].customer_id)
LIST = {"入門": 890, "標準": 1490, "連鎖": 1200}
def stores(i, month):                                        # 現在的店數＝月費 ÷ 每店單價；資料沒有直接存
    x = c.loc[i]; base = LIST[x.plan] * (1 - x.discount); first = e[(e.customer_id == i) & (e.type == "new")].mrr_delta.iloc[0] * (2 if x.promo else 1)
    per = base + (300 if i in att or first / x.stores - base > 150 else 0); return max(1, round(m.loc[i, month] / per))
d = u[u.month == data.LAST].copy(); d["seg"] = c.segment.reindex(d.customer_id).to_numpy(); d["mrr"] = [m.loc[i, data.LAST] for i in d.customer_id]; d["st"] = [stores(i, data.LAST) for i in d.customer_id]; d["per"] = d.requests / d.st; d["unit"] = d.cost / d.requests
if d.empty: sys.exit("沒有用量")
print(f"[每店每月幾份草稿] 中位數 {d.per.median():.0f}、九成低於 {d.per.quantile(.9):.0f}、最高 {d.per.max():.0f}；{len(d)} 家共 {d.st.sum():,} 店")
x = d.loc[d.cost.idxmax()]; print(f"  成本最高的 {x.customer_id} 號：{x.st} 店、{x.requests:,} 份，每店 {x.per:.0f} 份，採用 {x.drafts_accepted / x.requests:.0%}；用最多的 13 家月費合計 {d.nlargest(13, 'cost').mrr.sum():,.0f}，連鎖以外的 {(d.seg != '連鎖').sum()} 家成本合計 {d[d.seg != '連鎖'].cost.sum():,.0f}")
print("[上限：每店每月免費 N 份，超過就停]"); rows = []
for n in (10, 30, 60, 100):
    cut = (d.requests - n * d.st).clip(lower=0); hit = d[cut > 0]; rows.append([n, len(hit), f"{(hit.seg == '連鎖').sum()}", f"{hit.mrr.sum():,.0f}", pct(hit.mrr.sum() / m[data.LAST].sum(), 0), f"{(cut * d.unit).sum():,.0f}"])
table(rows, ["N", "被擋的客戶", "其中連鎖", "它們的月費", "占全公司", "每月省下（元）"])
ch = d[d.seg == "連鎖"]; allst = d.groupby("seg").st.sum()
print("[按量：每份草稿收 6 元]"); bill = d.requests * 6; p = u[u.month == "2026-11"].set_index("customer_id").requests; both = d[d.customer_id.isin(p.index)]; jump = both.requests / p[both.customer_id].to_numpy()
print(f"  收 {bill.sum():,.0f} 元、成本 {d.cost.sum():,.0f}；帳單中位數 {bill.median():,.0f}、最大 {bill.max():,.0f}（月費 {d.mrr[bill.idxmax()]:,.0f} 的 {bill.max() / d.mrr[bill.idxmax()]:.0%}）；和上個月差三成以上：全部 {pct(((jump > 1.3) | (jump < .7)).mean(), 0)}、連鎖 {pct(((jump > 1.3) | (jump < .7))[both.seg == '連鎖'].mean(), 0)}")
print("[加購：每店每月 200 元] 假設現在有用的客戶裡，各區隔有多少比例會買")
rows = []
for name, t in [("保守", dict(單店=.05, 多店=.2, 連鎖=.3, 診所=.4)), ("中間", dict(單店=.1, 多店=.4, 連鎖=.5, 診所=.6)), ("只有用最多的一半連鎖買", None)]:
    if t: inc = sum(t[s] * allst[s] * 200 for s in t); cost = sum(t[s] * d[d.seg == s].cost.sum() for s in t)
    else: top = ch.nlargest(len(ch) // 2, "per"); inc, cost = top.st.sum() * 200, top.cost.sum()
    rows.append([name, f"{inc:,.0f}", f"{cost:,.0f}", f"{inc - cost:,.0f}"])
table(rows, ["", "收入", "模型成本", "差額"]); bad = d[d.cost > d.st * 200]; print(f"  付 200 元還蓋不過自己模型成本的客戶：{len(bad)} 家，全是{'、'.join(sorted(set(bad.seg)))}" if len(bad) else "  沒有客戶的模型成本超過 200 元／店")
print("[混合：加購每店 200 元含 60 份，全公司共用；超過每份 5 元]"); over = (ch.requests - 60 * ch.st).clip(lower=0); inc = ch.st * 200 + over * 5
print(f"  {len(ch)} 家連鎖全部買的話：收入 {inc.sum():,.0f}（其中超量 {(over * 5).sum():,.0f}，{(over > 0).sum()} 家），成本 {ch.cost.sum():,.0f}；最不賺的一家毛利率 {((inc - ch.cost) / inc).min():.0%}")
one = float(ch.mrr.mean()); g1 = one * (1 - data.PAY_RATE) - data.SERVICE["連鎖"]
print(f"  比現在多收 {inc.sum():,.0f}；有用 AI 的連鎖平均每家每月貢獻 {g1:,.0f} 元 → 因此離開 {inc.sum() / g1:.0f} 家就全部抵銷；只有一半買時是 {inc.sum() / 2 / g1:.0f} 家")
print("[單價和用量一起動] 一個月的模型成本（元）；括號是模型成本超過月費兩成的客戶數"); rows = []
for g in (1, 3, 10): rows.append([f"用量 ×{g}", *[f"{d.cost.sum() * g * x:,.0f}（{int((d.cost * g * x > .2 * d.mrr).sum())}）" for x in (.1, .5, 1, 3)]])
table(rows, ["", "單價 ×0.1", "單價 ×0.5", "單價照假設", "單價 ×3"])
