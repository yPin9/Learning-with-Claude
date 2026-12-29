"""做得完嗎、哪一筆會晚、拿掉哪一個項目最划算。"""
from plan import *
from pslib.fmt import table

W = draw(items.index); CARE = ["RM-07", "RM-15", "RM-11"]; care = items.weeks_mid[CARE].sum(); others = [i for i in items.index if i not in BY_DUE]
cases = {"只做承諾，其他全停": dict(order=BY_DUE), f"先留 {care} 人週給維運": dict(order=BY_DUE, reserve=care), "16 項同時開工": dict(order=list(items.index), spread=True), "先做 RM-04、05，再做承諾": dict(order=["RM-04", "RM-05", *BY_DUE], reserve=care)}
print(f"[準時機率] 抽 4,000 次；一個項目一週最多 {LIMIT:.0f} 人週；排序照到期日"); rows = []
for name, k in cases.items(): p, a = ontime(finish(w=W, **k)); rows.append([name, *[f"{p[c]:.0%}" for c in need], f"{a:.0%}"])
table(rows, ["", *need, "全部"])
f = finish(BY_DUE, W, care); print("[做完的日期，先留維運] 一半的機會／八成的機會"); print("  " + "\n  ".join(f"{i} {items.title[i]}：{date(np.quantile(f[i], .5))[5:]} ／ {date(np.quantile(f[i], .8))[5:]}" for i in BY_DUE))
print("[中估加起來做得完，為什麼還會晚] RM-01 中估 18 人週；3/31 之前有 " + f"{workday('2027-03-31')} 個工作天")
for x in (1.5, 2.0, 3.0): p, a = ontime(finish(BY_DUE, W, care, limit=x)); print(f"  一個項目一週最多塞 {x} 人週：C-01 準時 {p['C-01']:.0%}，全部準時 {a:.0%}")
p0, a0 = ontime(f); print(f"[拿掉一個項目] 先留維運；其餘承諾全部準時的機率原本是 {a0:.0%}"); rows = []
for i in BY_DUE:
    keep = [c for c in need if i not in need[c]]; g = finish([j for j in BY_DUE if j != i], W, care); _, a = ontime(g, keep); _, b = ontime(f, keep); lost = promises[~promises.commit_id.isin(keep)]
    rows.append([f"{i} {items.title[i]}", int(items.weeks_mid[i]), "、".join(lost.commit_id), f"{lost.mrr_at_risk.sum():,}", f"{b:.0%} → {a:.0%}"])
table(rows, ["拿掉", "釋出", "會跳票的", "牽涉月費", "剩下的全部準時"])
