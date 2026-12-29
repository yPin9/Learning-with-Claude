"""下一批 20 通電話：過關線訂在三分之一，分得出「真的是主因」和「不是」嗎？"""
from scipy.stats import binom
from ci import ci, closed
from pslib.fmt import pct, table

d = closed(); t = d[d.interviewed == 1]; N, PASS = 20, 7                  # 20 通裡至少 7 通才算到三分之一
DEF = {"窄：沒人負責、薪資整合": ["沒有人負責導入", "薪資整合"], "中：再加上怕店長不用": ["沒有人負責導入", "薪資整合", "擔心店長不用"],
       "寬：再加上原本就是人資系統": ["沒有人負責導入", "薪資整合", "擔心店長不用", "對方原本就是人資系統"]}
rows = []
for name, k in DEF.items():
    x = int(t.reason_by_customer.isin(k).sum()); p = x / len(t); rows.append([name, f"{x}/{len(t)}＝{pct(p, 0)}", f"{pct(ci(x, len(t))[0], 0)}–{pct(ci(x, len(t))[1], 0)}", pct(binom.sf(PASS - 1, N, p), 0)])
print(f"[怎麼算「和導入有關」] 過關＝{N} 通裡至少 {PASS} 通"); table(rows, ["定義", "上一批 27 通", "95% 區間", "照這個比例會過關的機會"])
print("[如果真正的比例是] " + "、".join(f"{pct(p, 0)} → 過關 {pct(binom.sf(PASS - 1, N, p), 0)}" for p in (.1, .2, .33, .5, .6)))
u = d[(d.result != "贏") & (d.interviewed == 0)]; print(f"[還能打給誰] 沒打過的 {len(u)} 家；2026-07 之後才結案的 {int((u.close_month >= '2026-07').sum())} 家")
