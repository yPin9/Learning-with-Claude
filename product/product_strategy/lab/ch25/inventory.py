"""承諾盤點：答應了誰、用什麼形式、做不到會怎樣、什麼時候才走得掉。"""
from plan import *
from pslib.fmt import table, wan

c, m, ai = data.customers().set_index("customer_id"), data.mrr_matrix(), data.load("ai_usage"); u = data.load("usage_monthly"); u = u[u.month >= "2026-10"]
print("[七筆承諾] 到期順序；續約月用簽約月推算，合約實際條款要看原件"); rows = []
for r in promises.sort_values("due").itertuples():
    k = int(r.customer_id) if str(r.customer_id).isdigit() else None
    rows.append([r.commit_id, r.form, r.item_id.replace("RM-", "").replace(";", "＋"), r.due[5:], r.penalty, f"{r.mrr_at_risk:,}", f"{int(c.start_month[k][5:])} 月" if k else "—", f"{c.discount[k]:.0%}" if k else "—", r.who_promised])
table(rows, ["", "形式", "項目", "到期", "罰則", "月費", "續約月", "折扣", "誰答應的"])
pen = promises[promises.penalty.isin(["可終止合約", "減收兩個月月費"])]; print(f"[有寫罰則的] {len(pen)} / {len(promises)} 筆：{'、'.join(pen.commit_id)}；月費合計 {pen.mrr_at_risk.sum():,}，占七筆的 {pen.mrr_at_risk.sum() / promises.mrr_at_risk.sum():.0%}")
ids = sorted({i for v in need.values() for i in v}); w = items.loc[ids, ["weeks_low", "weeks_mid", "weeks_high"]].sum()
print(f"[加起來] {len(ids)} 個項目，{w.iloc[0]}／{w.iloc[1]}／{w.iloc[2]} 人週，占一季 {data.CAPACITY} 的 " + "／".join(f"{x / data.CAPACITY:.0%}" for x in w))
hard = sorted({i for k in pen.commit_id for i in need[k]}); print(f"  有罰則的項目：{'、'.join(hard)}，中估 {items.weeks_mid[hard].sum()} 人週；沒有罰則才牽涉到的：{'、'.join(i for i in ids if i not in hard)}，{items.weeks_mid[[i for i in ids if i not in hard]].sum()} 人週")
print("[同一個項目，幾個人在等] " + "；".join(f"{i} {items.title[i]}：{'、'.join(k for k, v in need.items() if i in v)}" for i in ids if sum(i in v for v in need.values()) > 1))
print("[照到期日累積] 到那一天為止要做完的人週（中估／高估），對照那天之前全部的產能"); seen = []
for d in sorted(set(due.values())):
    seen = sorted({*seen, *(i for k in need if due[k] == d for i in need[k])}); print(f"  {d}  {items.weeks_mid[seen].sum():>3} ／ {items.weeks_high[seen].sum():>3}   產能 {workday(d) * PER_DAY:.0f}（{workday(d)} 個工作天）")
print("[五家客戶有沒有在用] 最近三個月平均"); table([[k, int(c.stores[k]), f"{u[u.customer_id == k].weeks_published.mean():.1f} 週", f"{u[u.customer_id == k].staff_seen_rate.mean():.0%}", f"{ai[(ai.customer_id == k) & (ai.month == data.LAST)].requests.sum():,}"] for k in (15, 721, 1373, 356, 1331)], ["客戶", "店數", "每月發布班表", "員工看過", "12 月 AI 草稿"])
j = data.load("japan_pilot").set_index("pilot_id").loc["J01"]; print(f"[C-06 答應的對象] J01：總部在{j.hq_country}、{j.stores} 店、六個月後{'還在用' if j.active_after_6m else '停用'}、卡住的地方「{j.blocker}」；試行表月費 {j.mrr:,}，承諾表寫 0")
