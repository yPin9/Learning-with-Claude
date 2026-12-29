"""AI 助理的模型成本：花在誰身上、占月費多少、每份被採用的草稿多少錢。單價是案例假設。"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from pslib import data, pnl, unit
from pslib.fmt import pct, table

c = data.customers().set_index("customer_id"); m = data.mrr_matrix(); u = data.load("ai_usage"); u["cost"] = data.ai_cost(u); u["seg"] = c.segment.reindex(u.customer_id).to_numpy()
u["mrr"] = [m.loc[i, k] for i, k in zip(u.customer_id, u.month)]; D = data.LAST; d = u[u.month == D].sort_values("cost", ascending=False).reset_index(drop=True); tot = d.cost.sum()
if d.empty or tot <= 0: sys.exit("這個月沒有 AI 用量，算不出成本")
print("[上線六個月]"); table([[k, len(g), f"{g.requests.sum():,}", f"{g.requests.sum() / len(g):.0f}", f"{g.cost.sum():,.0f}", pct(g.cost.sum() / m[k].sum()), pct(g.drafts_accepted.sum() / g.requests.sum(), 0)] for k, g in u.groupby("month")],
      ["", "用過的客戶", "草稿", "平均一家", "模型成本（元）", "占全部月費", "草稿被採用"])
b = d.set_index("customer_id").requests
for x in ("2026-07", "2026-10"): a = u[u.month == x].set_index("customer_id").requests; k = a.index.intersection(b.index); print(f"  {int(x[-2:])} 月和 12 月都有用的 {len(k)} 家：草稿 {a[k].sum():,} → {b[k].sum():,}（{b[k].sum() / a[k].sum() - 1:+.0%}）")
q = d.cost.quantile; r = d.cost / d.mrr
print(f"[{D} 一家客戶一個月的模型成本] 中位數 {q(.5):.0f} 元、平均 {d.cost.mean():.0f} 元、九成的客戶低於 {q(.9):,.0f} 元、最大 {d.cost.max():,.0f} 元")
print("  累計占比：" + "、".join(f"前 {n} 家（{pct(n / len(d), 0)}）{pct(d.cost[:n].sum() / tot, 0)}" for n in (1, 5, 13, 27)) + f"；後面一半的客戶 {pct(d.cost[len(d) // 2:].sum() / tot)}")
print("[依區隔]"); table([[s, len(g), f"{len(g) / c[~c.churned & (c.segment == s)].shape[0]:.0%}", f"{g.requests.median():.0f}", f"{g.cost.sum():,.0f}", pct(g.cost.sum() / tot, 0), pct(g.cost.sum() / g.mrr.sum()), f"{g.cost.sum() / g.requests.sum():.2f}", f"{g.cost.sum() / g.drafts_accepted.sum():.2f}"] for s in data.SEGMENTS for g in [d[d.seg == s]]],
      ["", "用過的客戶", "占該群", "草稿中位數", "模型成本", "占成本", "占這些客戶的月費", "每份草稿", "每份採用的草稿"])
print("[成本最高的五家] 貢獻毛利是扣掉手續費與服務成本之後"); table([[f"{x.customer_id}", f"{x.requests:,}", f"{x.mrr:,.0f}", f"{x.cost:,.0f}", pct(x.cost / x.mrr, 0), f"{unit.margin(x.mrr, x.seg):,.0f}", f"{unit.margin(x.mrr, x.seg) - x.cost:,.0f}"] for x in d[:5].itertuples()],
      ["客戶編號", "草稿", "月費", "模型成本", "占月費", "貢獻毛利", "再扣模型成本"])
f = data.load("finance_monthly").set_index("month").loc[D]; rd = f.rd * pnl.PEOPLE["AI 助理"] / sum(pnl.PEOPLE.values()); dc = data.load("direct_costs"); dc = float(dc[(dc.month == D) & (dc["product"] == "AI 助理")].amount.sum())
print(f"[整個產品一個月] 模型 {tot:,.0f}、客服 {dc - tot:,.0f}、研發 {pnl.PEOPLE['AI 助理']} 人 {rd:,.0f} → 合計 {dc + rd:,.0f} 元，模型占 {tot / (dc + rd):.0%}；收入 0")
