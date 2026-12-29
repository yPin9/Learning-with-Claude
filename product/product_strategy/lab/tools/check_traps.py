"""重算每一個埋好的陷阱。算不出來就 exit 1：資料改了，教材的說法也要跟著改。
用法：uv run python tools/check_traps.py [T01 T05 ...]    會洩漏答案，做完練習 E 再看。"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import numpy as np
from pslib import cohorts, data, pnl, portfolio, pricing, unit
from pslib.fmt import pct, wan

C = data.customers(); LIVE = C[~C.churned]
seg = lambda s: C[C.segment == s]


def t01():
    act = unit.snapshot(); bl = unit.cac("2026-01", "2026-12"); al = unit.allocate_cac("2026-01", "2026-12")
    ch = cohorts.monthly_churn(); ch = ch[ch.month >= "2026-01"]; r = ch.lost.sum() / ch.start.sum()
    arpa = sum(v["mrr"] for v in act.values()) / sum(v["n"] for v in act.values()); x = unit.ltv_formula(arpa, .85, r) / bl
    one = unit.ltv_observed(seg("單店"), act["單店"]["margin"]) / al["單店"]; big = unit.ltv_observed(seg("連鎖"), act["連鎖"]["margin"]) / al["連鎖"]
    return x > 3 and one < 1.6, f"全公司 LTV/CAC {x:.1f}（公式、混算）；拆開看 24 個月內已折現：單店 {one:.1f}、連鎖 {big:.1f}"


def t02():
    a = cohorts.survival(C[C.promo == 1], 6)[6]; b = cohorts.survival(C[(C.promo == 0) & (C.segment == "單店") & (C.industry == "餐飲")], 6)[6]
    return a < b - .2, f"滿 6 個月還在：開年半價 {pct(a)}、同類非促銷 {pct(b)}"


def t03():
    m = cohorts.monthly_churn().set_index("month").rate; a, b = m["2026-06":"2026-08"].mean(), m["2026-10":"2026-12"].mean()
    old = m["2025-10":"2026-04"].mean()
    return b < a - .01 and b >= old - .004, f"月流失 6–8 月 {pct(a)} → 10–12 月 {pct(b)}，看似改善；2025-10～2026-04 是 {pct(old)}"


def t04():
    r = cohorts.revenue_retention(); s = {k: cohorts.revenue_retention(seg(k).customer_id)["nrr"] for k in data.SEGMENTS}
    return r["survivors_only"] > 1.1 > r["nrr"] and s["單店"] < .75 and s["連鎖"] > 1.1, \
        f"NRR 正確 {pct(r['nrr'])}、只算倖存者 {pct(r['survivors_only'])}；分開看 " + "、".join(f"{k} {pct(v)}" for k, v in s.items())


def t05():
    e = data.load("mrr_events"); x = e[(e.type == "expansion") & (e.month >= "2026-01")].groupby("cause").mrr_delta.sum(); p = x["優惠到期"] / x.sum()
    return p > .1, f"2026 擴張 MRR 有 {pct(p)} 是優惠到期恢復原價"


def t06():
    k = C[C.pos_connected_month != ""]; n = C[C.pos_connected_month == ""]
    i = {m: j for j, m in enumerate(data.MONTHS)}
    base = C[C.age >= 6]; early = np.array([bool(m) and i[m] - s <= 6 for m, s in zip(base.pos_connected_month, base.start_i)])
    f = lambda g: 1 - cohorts.survival(g.assign(age=g.age - 6), 12)[12]
    a, b = f(base[early & (base.age > 6)]), f(base[~early & (base.age > 6)])
    return n.churned.mean() - k.churned.mean() > .1 and abs(a - b) < .08, \
        f"有串 POS 的流失 {pct(k.churned.mean())}、沒串 {pct(n.churned.mean())}；改從第 6 個月起算、只看當時有沒有串：之後 12 個月流失 {pct(a)} 對 {pct(b)}"


def t07():
    ok, bad = pricing.psm_clean(pricing.survey()); r = {k: pricing.psm(d) for k, d in ok.groupby("segment")}; a = pricing.psm(ok)
    return r["單店"]["pme"] < a["opp"] < r["診所"]["pmc"], \
        f"合在一起的最佳價 {a['opp']:.0f}；單店可接受 {r['單店']['pmc']:.0f}–{r['單店']['pme']:.0f}、診所 {r['診所']['pmc']:.0f}–{r['診所']['pme']:.0f}（丟掉矛盾答卷 {bad} 份）"


def t08():
    d = data.load("deals"); l = d[d.result.isin(["沒有決定", "輸給競品"])]; v = l[l.interviewed == 1]
    a = (l.reason_by_sales == "價格太高").mean(); b = v.reason_by_customer.isin(["價格", "預算真的不夠"]).mean(); nd = (l.result == "沒有決定").mean()
    return a > .5 and b < .2 and nd > .6, f"業務填「價格太高」{pct(a)}；電訪 {len(v)} 家，客戶說價格的 {pct(b)}；沒成交裡 {pct(nd)} 是沒有做決定"


def t09():
    d = C[C.channel == "業務"]; q = d.start_month.str[5:].astype(int) % 3 == 0
    a, b = d[q].discount.mean(), d[~q].discount.mean()
    return a - b > .04, f"業務折扣：季末月 {pct(a)}、其他月 {pct(b)}"


def t10():
    p = data.load("pmf_survey"); y = p.if_gone == "非常失望"; g = y.groupby(p.segment).agg(["mean", "size"])
    return y.mean() < .4 < g.loc["診所", "mean"] and g.loc["單店", "mean"] < .35, f"非常失望 {pct(y.mean())}；" + "、".join(f"{k} {pct(r['mean'])}（{int(r['size'])} 份）" for k, r in g.iterrows())


def t11():
    a = data.load("ai_usage"); a = a[a.month == data.LAST].copy(); a["cost"] = data.ai_cost(a); a = a.sort_values("cost", ascending=False)
    k = max(1, len(a) // 20); p = a.cost[:k].sum() / a.cost.sum(); m = data.mrr_matrix()[data.LAST].loc[a.customer_id].to_numpy(); q = (a.cost / m).max()
    return p > .5, f"AI 成本 {wan(a.cost.sum(), 1)}／月，{k} 家（5%）用掉 {pct(p)}；中位數 {a.cost.median():.0f} 元，最高一家占自己月費的 {pct(q)}"


def t12():
    l = data.load("launch_attendance"); w = l.assign(cal=l.start_week + l.weeks_since).groupby("cal").active_stores.sum()
    x = l[(l.weeks_since == 8)].groupby("source")[["active_stores", "started"]].sum(); r = x.active_stores / x.started
    flat = w[18:26].mean() / w[8:14].mean()
    return r["試用名單"] > .8 and r["一般"] < .45, f"第 8 週還在用：試用名單 {pct(r['試用名單'])}、一般 {pct(r['一般'])}；每週使用店數後段是前段的 {flat:.2f} 倍，看起來沒掉"


def t13():
    j = data.load("japan_pilot"); g = j.groupby("hq_country").active_after_6m.agg(["sum", "size"])
    return g.loc["台灣", "size"] > g.loc["日本", "size"], f"日本試行 {j.active_after_6m.sum()}/{len(j)} 續用；總部在日本的只有 {g.loc['日本', 'sum']}/{g.loc['日本', 'size']}"


def t14():
    a, b = pnl.product_pnl("收入"), pnl.product_pnl("人力"); x = [d["徵才"]["profit"] / 6 for d in (a, b)]; c = a["徵才"]["contribution"] / 6
    return x[0] - x[1] > 1e5, f"徵才每月：按收入分攤 {wan(x[0], 1)}、按人力分攤 {wan(x[1], 1)}、不含分攤 {wan(c, 1)}；排班按收入分攤是 {wan(a['排班']['profit'] / 6, 1)}、按人力是 {wan(b['排班']['profit'] / 6, 1)}"


def t15():
    f = data.load("finance_monthly").set_index("month"); h = f["2026-07":]; naive = -h.net_cash_flow.mean()
    L = f.loc[data.LAST]; real = -(L.mrr + L.jobs_revenue - L[["hosting_payment_ai", "support", "sales_marketing", "rd", "admin"]].sum()); cash = L.cash_end
    pre = f.of_which_prepay_campaign.sum()
    return cash / naive > cash / real * 1.4, f"現金 {wan(cash)}；用半年平均淨流出算能撐 {cash / naive:.0f} 個月，用 12 月收入與費用算是 {cash / real:.0f} 個月（11 月年繳活動先收了 {wan(pre)}）"


def t16():
    e = data.load("mrr_events"); k = C[(C.segment == "連鎖") & (C.start_month >= "2026-01")].customer_id; land = e[(e.type == "new") & e.customer_id.isin(k)].mrr_delta.mean()
    s = unit.snapshot()["連鎖"]; a = unit.allocate_cac("2026-01", "2026-12")["連鎖"]
    x, y = unit.payback(a, s["margin"]), unit.payback(a, unit.margin(land, "連鎖"))
    return y - x >= 3, f"連鎖回收期：用現有客戶平均月費 {s['arpa']:,.0f} 算 {x} 個月，用新客實際起始月費 {land:,.0f} 算 {y} 個月"


def t17():
    u = data.load("usage_monthly").merge(C[["customer_id", "start_month", "start_i", "churn_i"]]); u = u[(u.month == u.start_month) & (u.start_i <= 29)]
    k = u.churn_i.isna() | (u.churn_i - u.start_i > 6); g = k.groupby(u.weeks_published).mean()
    return g[4] - g[0] > .4, f"首月發布 0 週的客戶半年後還在 {pct(g[0])}、4 週的 {pct(g[4])}；產生器是先決定誰會走、再給使用習慣，所以這是徵兆，不是原因"


def t18():
    r, c = data.load("roadmap").set_index("item_id"), data.load("commitments"); ids = sorted({i for x in c.item_id for i in x.split(";")}); w = r.loc[ids]
    return w.weeks_mid.sum() / data.CAPACITY > .6, f"七筆承諾要 {w.weeks_low.sum()}／{w.weeks_mid.sum()}／{w.weeks_high.sum()} 人週，一季可規劃 {data.CAPACITY}；有寫罰則的 MRR {wan(c[c.penalty.isin(['可終止合約', '減收兩個月月費'])].mrr_at_risk.sum(), 1)}"


def t19():
    m = data.load("market_firms"); top = m.registrations.sum(); real = (m.registrations * (1 - m.no_employee_share) * m.shift_work_share * m.avg_sites).sum(); sites = len(LIVE)
    return top / real > 4, f"登記家數 {top:,}；扣掉沒有員工與不排班的，剩 {real:,.0f} 個據點；現有 {sites:,} 家客戶"


ALL = {k.upper(): v for k, v in list(globals().items()) if k[0] == "t" and k[1:].isdigit()}
if __name__ == "__main__":
    want = [a.upper() for a in sys.argv[1:]] or list(ALL); bad = 0
    for k in want:
        if k not in ALL: sys.exit(f"沒有 {k} 這個編號")
        ok, msg = ALL[k](); bad += not ok; print(f"{k} {'重現' if ok else '沒有重現'}  {msg}")
    sys.exit(1 if bad else 0)
