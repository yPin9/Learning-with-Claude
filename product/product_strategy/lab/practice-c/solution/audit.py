"""參考實作：七個數字各重算一次，再把它們串成一個故事。只用 ring 的資料和 pslib，不看 methods.py。"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import numpy as np
from ring import DISCOUNT, FIRST, KINDS, LAST, churn, load, margin
from pslib import cohorts, unit
from pslib.fmt import pct, table

d = load(); c, m = d["c"], d["m"]; a, b = m[FIRST], m[LAST]; gb = c.channel == "公會團購"; new = c[c.start_month >= "2026-01"]
print(f"[1 成長] {b.sum() / a.sum():.2f} 倍；增加 {b.sum() - a.sum():,} 元，其中 2026 新客 {b[new.index].sum():,}、老客戶 {b.drop(new.index).sum() - a.sum():+,}；團購 {gb.sum()} 家現在付 {b[gb].sum():,}")

S = {k: cohorts.survival(c[(c.kind == k) & ~gb], 24) for k in KINDS}; print(f"[2 留存] 還在 {(~c.churned).sum()} ÷ 累計 {len(c)} ＝ {pct((~c.churned).mean())}；存活曲線滿 12 個月 {pct(cohorts.survival(c[~gb], 12)[12])}")
table([[k, len(g), int(g.churned.sum()), pct(S[k][12], 0), pct(S[k][24], 0), int((g.age - g.churned >= 24).sum())] for k in KINDS for g in [c[(c.kind == k) & ~gb]]], ["不含團購", "家數", "離開", "12 月", "24 月", "看得到滿 24 月"])

r = cohorts.revenue_retention(None, FIRST, LAST, m); big = b.idxmax(); r2 = cohorts.revenue_retention(None, FIRST, LAST, m.drop(big))
print(f"[3 淨留存] 期初 {r['base']} 家：NRR {pct(r['nrr'])}、GRR {pct(r['grr'])}、只算倖存者 {pct(r['survivors_only'])}；最大一家 {a[big]:,} → {b[big]:,}，拿掉後 NRR {pct(r2['nrr'])}")

s = d["spend"]; s = s[s.month >= "2026-01"]; by = s.groupby("item").amount.sum().sort_values(ascending=False); cac, ad = by.sum() / len(new), by["廣告"] / len(new); q = churn(c, m.columns)
now = b[b > 0]; old_m = np.mean([margin(x, c.kind[i]) for i, x in now.items()]); new_m = np.mean([margin(m.loc[i, t], k) for i, t, k in zip(new.index, new.start_month, new.kind)])
print(f"[4 單位經濟] 2026 獲客支出 {by.sum():,} ÷ 新客 {len(new)} ＝ {cac:,.0f} 元，廣告只占 {pct(by['廣告'] / by.sum(), 0)}（{ad:,.0f} 元）；月流失 {pct(q, 2)}")
for name, v, k in [("月費、只算廣告", now.mean(), ad), ("毛利、只算廣告", old_m, ad), ("毛利、完整成本", old_m, cac), ("新客毛利、完整成本", new_m, cac)]: print(f"  {name}：{v:,.0f} ÷ {pct(q, 2)} ÷ {k:,.0f} ＝ {v / q / k:.1f}")
curve = cohorts.survival(c[~gb], 24); two = float((curve[:-1] * new_m / (1 + DISCOUNT) ** (np.arange(24) / 12)).sum()) / cac
print(f"  只算 24 個月 {two:.1f}；回本：現有客戶毛利 {cac / old_m:.1f}、新客 {unit.payback(cac, new_m)}、計入流失 {unit.payback(cac, new_m, curve)} 個月")

v = d["survey"]; y = v.answer == "非常失望"; w = lambda k, n: (lambda p, N: (max(0, p - 1.96 * (p * (1 - p) / N) ** .5), min(1, p + 1.96 * (p * (1 - p) / N) ** .5)))((k + 1.92) / (n + 3.84), n + 3.84)      # 調整 Wald
rows = [("使用滿一年", v.months_used >= 12), ("全部", v.months_used >= 0), *[(k, v.kind == k) for k in KINDS]]
print("[5 契合]"); table([[n, int(g.sum()), int(y[g].sum()), pct(y[g].mean(), 0), "%.0f%%–%.0f%%" % tuple(100 * x for x in w(int(y[g].sum()), int(g.sum())))] for n, g in rows], ["", "份數", "非常失望", "比例", "95% 區間"])

x = d["ai"].sort_values("model_cost", ascending=False); cost, fee = x.model_cost.sum(), x.addon_fee.sum(); lose = x[x.model_cost > x.addon_fee]; n10 = -(-len(x) // 10)
print(f"[6 AI] 加購費 {fee:,}、模型成本 {cost:,.0f}：毛利率 {pct(1 - cost / fee, 0)}；{len(lose)}/{len(x)} 家倒貼，合計 {(lose.model_cost - lose.addon_fee).sum():,.0f} 元；最重 {n10} 家占成本 {pct(x.model_cost[:n10].sum() / cost, 0)}，最大 {x.model_cost.max():,.0f} 元；中位數 {x.model_cost.median():.0f} 元")
cap = 150; keep = np.minimum(x.model_cost, cap).sum(); print(f"  如果每家的模型成本封頂 {cap} 元：毛利率 {pct(1 - keep / fee, 0)}，被擋到的 {(x.model_cost > cap).sum()} 家")
