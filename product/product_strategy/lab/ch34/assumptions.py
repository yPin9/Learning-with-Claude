"""先檢查模型：範圍從哪裡來、拿 2026 年回測、哪個假設最要緊、要壞到多少才跌破紅線。"""
import numpy as np
from model import BASE, DEC, FLOOR, L, P, WAN, end, first, run, state
from pslib import data, scenario
from pslib.fmt import table

y = L.M[-12:]; e = data.load("mrr_events"); e = e[e.month >= y[0]].merge(L.cust.reset_index()[["customer_id", "billing", "promo", "start_i"]]); q = lambda s: [float(s.reindex(y[i:i + 3], fill_value=0).mean()) for i in (0, 3, 6, 9)]
new = e[(e.type == "new") & (e.promo == 0)]; grow = e[(e.type == "expansion") & (e.cause != "優惠到期")]; bad = e[e.type.isin(["churn", "contraction"]) & (e.promo == 0) & (e.billing == "月繳")]
pool = L.mrr.loc[L.cust.index[(L.cust.billing == "月繳") & (L.cust.promo == 0)]].sum(); lost = bad.groupby("month").mrr_delta.sum().reindex(y, fill_value=0); rate = [-sum(lost[m] for m in y[i:i + 3]) / sum(pool[L.M[L.M.index(m) - 1]] for m in y[i:i + 3]) for i in (0, 3, 6, 9)]
due = kept = 0.0
for i in L.ANNUAL:
    lv, s = L.mrr.loc[i].to_numpy(float), int(L.cust.start_i[i])
    for j in range(DEC - 11, DEC + 1):
        if j > s and (j - s) % 12 == 0 and lv[j - 1] > 0: due += lv[j - 1]; kept += min(lv[j - 1], lv[j])
print("[2026 年實際，不含開年半價] 四季平均")
a, g = q(new.groupby("month").mrr_delta.sum()), q(grow.groupby("month").mrr_delta.sum())
table([["每月新增月費", *(f"{x:,.0f}" for x in a)], ["加店與加購", *(f"{x:,.0f}" for x in g)], ["月繳客戶每月流失", *(f"{x:.1%}" for x in rate)]], ["", "第一季", "第二季", "第三季", "第四季"])
share = new[new.billing == "年繳"].mrr_delta.sum() / new.mrr_delta.sum(); print(f"  年繳續約率（算月費）{kept / due:.1%}；新客月費裡年繳占 {share:.0%}")
real = {**BASE, "每月新增月費": new.mrr_delta.sum() / 12, "加店與加購": grow.mrr_delta.sum() / 12, "月繳客戶每月流失": float(np.mean(rate)), "年繳續約率": kept / due, "新客付年繳的比例": share, "投資的額外現金": 0}
u = data.load("ai_usage"); ai = data.ai_cost(u).groupby(u.month).sum().reindex(y, fill_value=0).to_numpy(); s0 = state(DEC - 12)
known = -(L.fin.sales_marketing.iloc[-12:].to_numpy() - s0["sm"]) - ai + L.mrr.loc[L.cust.index[L.cust.promo == 1], y].sum().to_numpy(); known[10] += L.PREPAY - L.BASE; known[11] -= L.BASE
back = run(real, s=s0, extra=known); act = L.fin.cash_end.iloc[-12:].to_numpy()
print(f"[回測] 從 2025-12 的現金出發走一次 2026：年底模型 {back[-1] / WAN:,.0f} 萬、實際 {act[-1] / WAN:,.0f} 萬；十二個月裡最大差 {np.abs(back - act).max() / WAN:,.0f} 萬")
if abs(back[-1] - act[-1]) > 2e6: raise SystemExit("回測差超過 200 萬，模型先不要用")

b = run(BASE, 18); n = run({**BASE, "投資的額外現金": 0}, 18)
print("[2027 照舊] 中間值，萬元"); table([[k, *(f"{x[t] / WAN:,.0f}" for t in (2, 5, 8, 11, 14, 17)), first(x, FLOOR)] for k, x in (("沒有任何投資", n), ("加上示範的投資", b))], ["", "3 月", "6 月", "9 月", "12 月", "28 年 3 月", "28 年 6 月", "跌破 300 萬"])
f = lambda p: float(end(p)) / WAN; rows = []
for k, (lo, mid, hi) in P.items(): x, z = f({**BASE, k: lo}), f({**BASE, k: hi}); rows.append((abs(z - x), [k, f"{lo:,}", f"{mid:,}", f"{hi:,}", f"{x:,.0f}", f"{z:,.0f}", f"{abs(z - x):,.0f}"]))
print(f"[一次動一個] 12 月底現金，其他放中間（{f(BASE):,.0f} 萬）"); table([r for _, r in sorted(rows, key=lambda r: -r[0])], ["", "壞", "中間", "好", "壞的時候", "好的時候", "擺動"])
print("[要壞到多少才跌破 300 萬] 其他放中間")
for k, lo, hi, show in (("每月新增月費", 0, 1e5, "{:,.0f} 元"), ("月繳客戶每月流失", .026, .15, "{:.1%}"), ("年繳續約率", .3, .92, "{:.0%}"), ("加店與加購", -50_000, 29_000, "{:,.0f} 元")):
    v = scenario.breakeven(f, BASE, k, lo, hi, target=300); print(f"  {k}：{'範圍內不會' if v is None else show.format(v)}（中間 {show.format(BASE[k])}）")
