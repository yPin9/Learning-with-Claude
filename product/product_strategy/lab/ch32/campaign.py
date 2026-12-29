"""十一月年繳八五折的真實代價：少收多少、等於借錢的利率多少、如果這些人本來會走呢。"""
import numpy as np
from scipy.optimize import brentq
from ledger import ANNUAL, BASE, M, OFF, PREPAY, cust, mrr
from pslib import cohorts
from pslib.fmt import pct, table, wan

lst = BASE * 12
print(f"[帳面] 原價一年 {wan(lst, 1)}，實收 {wan(PREPAY, 1)}，少收 {wan(lst - PREPAY, 1)}；攤成 12 個月，每月少認列 {wan(BASE * OFF, 1)}")
pv = lambda r, s: sum(x / (1 + r) ** k for k, x in enumerate(s))
def rate(s):
    """先拿 PREPAY，放棄之後的 s（每月一筆，第一筆在今天）。回傳月利率；放棄的比拿到的還少，回 None。"""
    s = np.asarray(s, float)
    return None if s.sum() <= PREPAY else brentq(lambda r: pv(r, s) - PREPAY, 0, 1)
def keep(ids, a):
    """a 月還在的這群月繳客戶，之後 12 個月（含當月）每月還付得到期初月費的幾成；加店不計。"""
    m = mrr.loc[ids]; j = M.index(a); x = m[M[j]]; x = x[x > 0]; w = m.loc[x.index].iloc[:, j:j + 12]
    return len(x), np.array([np.minimum(w.iloc[:, k], x).sum() / x.sum() for k in range(12)])

mon = cust.index[(cust.billing != "年繳")]; n, k1 = keep(mon, "2025-11"); old = cust.index[(cust.billing != "年繳") & (cust.start_i <= M.index("2025-11") - 12)]; n2, k2 = keep(old, "2025-11")
rows = []
for name, k in (("一個都不會走", np.ones(12)), (f"像去年 11 月的月繳客戶（{n} 家）", k1), (f"像其中用滿一年的（{n2} 家）", k2)):
    s = BASE * k; r = rate(s); rows.append([name, pct(k.mean()), wan(s.sum(), 1), wan(s.sum() - PREPAY, 1), "—" if r is None else f"{r:.1%}", "—" if r is None else f"{(1 + r) ** 12 - 1:.0%}"])
print("[如果沒有這個活動，這批人接下來 12 個月會付多少]"); table(rows, ["假設他們", "平均付得到", "會付", "為活動少拿", "月利率", "年利率"])
flat = lambda c: sum((1 - c) ** k for k in range(12)) / 12
c0 = brentq(lambda c: flat(c) - (1 - OFF), 0, .5); print(f"[打平] 每月固定流失 {c0:.1%} 時，一年付得到的剛好是 85%；高過這個數字，活動是賺的（先不算利息）")
r11 = brentq(lambda r: pv(r, np.ones(12)) - 11, 0, 1); print(f"[折少一點] 年繳付 11 個月用 12 個月（折 {1 / 12:.1%}）：等於月利率 {r11:.1%}、年利率 {(1 + r11) ** 12 - 1:.0%}；打平的每月流失 {brentq(lambda c: flat(c) - 11 / 12, 0, .5):.1%}")
g = cust.loc[ANNUAL]; one_shop = g[g.segment == "單店"]; print(f"[一年後] 年繳單店滿 12 個月還在的比例 {pct(cohorts.survival(one_shop, 12)[12])}；十一月這批人會在同一個月一起決定要不要續")
try: rate([PREPAY * .5]); ok = rate([PREPAY * .5]) is None
except ValueError: ok = False
if not ok: raise SystemExit("放棄的錢比拿到的少，利率應該沒有解")
