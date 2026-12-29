"""四種處理各要多少錢，換個順序和換個範圍能救回多少，以及本章示範的一季計畫。"""
from plan import *
from pslib.fmt import table, wan

rd = data.load("finance_monthly").rd.iloc[-1]; WEEK = rd * 3 / data.CAPACITY; gm = lambda mrr, n: mrr * (1 - data.PAY_RATE) - data.SERVICE["連鎖"] * n
print(f"[一人週多少錢] 12 月研發費用 {rd:,.0f} × 3 ÷ {data.CAPACITY} ＝ {wan(WEEK, 1)}（含開會、修錯、請假的時間）；七筆承諾 {wan(55 * WEEK)}"); rows = []
for i in BY_DUE:
    p = promises[[i in need[k] for k in promises.commit_id]]; paid = p[p.mrr_at_risk > 0]; g = gm(paid.mrr_at_risk.sum(), len(paid)); cost = items.weeks_mid[i] * WEEK
    rows.append([f"{i} {items.title[i]}", wan(cost), "、".join(p.commit_id), f"{g:,.0f}", f"{cost / g:.0f} 個月" if g else "表上沒有收入"])
table(rows, ["", "做的成本", "誰在等", "這些客戶每月毛利", "留住多久才打平"])
r = promises.set_index("commit_id").mrr_at_risk; print(f"[C-02 的罰則] 兩個月月費 {r['C-02'] * 2:,} 元；做出來 {wan(items.weeks_mid['RM-02'] * WEEK)}，是罰則的 {items.weeks_mid['RM-02'] * WEEK / (r['C-02'] * 2):.0f} 倍")

EXPORT = {"RM-01a": (5., 8., 13.), "RM-01b": (7., 10., 17.)}      # 假設：第一段只匯出檔案，第二段補成完整串接，兩段加起來等於原本的 12／18／30。要工程師重估
W = draw([*items.index, *EXPORT], weeks=EXPORT); care = 19; name = ["C-01", "C-02", "C-03", "C-04", "C-05", "C-06"]
print("[先留 19 人週給維運，換順序或換範圍]"); rows = []
for t, order in (("照到期日", BY_DUE), ("最長的先開工", ["RM-01", *[i for i in BY_DUE if i != "RM-01"]]), ("最長的先開工，不做日文", ["RM-01", "RM-03", "RM-02", "RM-13", "RM-14"]), ("串接縮成匯出，不做日文", ["RM-01a", "RM-03", "RM-02", "RM-13", "RM-14"])):
    f = finish(order, W, care); f = {("RM-01" if k == "RM-01a" else k): v for k, v in f.items()}; f.setdefault("RM-09", np.full(4000, np.inf)); p, _ = ontime(f)
    ok = [c for c in need if not (c == "C-06" and "RM-09" not in order)]; rows.append([t, *[f"{p[c]:.0%}" if c in ok else "改答覆" for c in name], f"{ontime(f, ok)[1]:.0%}"])
table(rows, ["", *name, "留下的全部準時"])

plan = ["RM-01a", "RM-03", "RM-02", "RM-13", "RM-01b", "RM-14"]; f = finish(plan, W, care); mid = lambda i: EXPORT[i][1] if i in EXPORT else items.weeks_mid[i]
used = sum(mid(i) for i in plan) + care; print(f"[示範計畫] 第一季中估：維運 {care}＋" + "＋".join(f"{i} {mid(i):.0f}" for i in plan) + f" ＝ {used:.0f} / {data.CAPACITY} 人週")
table([[i, date(np.quantile(f[i], .5)), date(np.quantile(f[i], .8)), date(np.quantile(f[i], .95))] for i in plan], ["", "五成", "八成", "九成五"])
bad = {i: v * 1.5 for i, v in W.items()}; g = finish(plan, bad, care); h = lambda x: {("RM-01" if k == "RM-01a" else k): v for k, v in x.items()} | {"RM-09": np.zeros(4000)}
ok = [c for c in need if c != "C-06"]; print("[如果每個項目實際都要一倍半的人週] 留下的承諾準時機率：" + "、".join(f"{c} {ontime(h(f), ok)[0][c]:.0%} → {ontime(h(g), ok)[0][c]:.0%}" for c in ok) + f"；RM-01b 的八成日期 {date(np.quantile(f['RM-01b'], .8))} → {date(np.quantile(g['RM-01b'], .8))}")
