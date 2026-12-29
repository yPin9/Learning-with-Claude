"""比值一樣，現金的命運可以完全不同。這裡故意讓公式的前提全部成立，看比值還漏掉什麼。"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from pslib import cohorts, data, unit
from pslib.fmt import pct, table

c = data.customers(); A, B = "2026-01", data.LAST; m = data.mrr_matrix(); now = m[B][m[B] > 0]
def churn(g): x = cohorts.monthly_churn(g); x = x[x.month >= A]; return x.lost.sum() / x.start.sum()
h, cac = churn(c), unit.cac(A, B); R = now.mean() * .85 / h / cac
g = c[c.segment == "連鎖"]; n = g[g.start_month >= A]; land = sum(m.loc[i, s] for i, s in zip(n.customer_id, n.start_month)) / len(n) * .85
biz = {"留得短、付得多": (cac, .10, R * cac * .10), "晴班的平均": (cac, h, R * cac * h), "留得久、付得少": (cac, .01, R * cac * .01),
       "連鎖，新客起始月費": (unit.allocate_cac(A, B)["連鎖"], churn(g), land)}          # (獲客成本, 月流失率, 每月毛利)
def back(k, q, v): return unit.payback(k, v, [(1 - q) ** t for t in range(121)], 120)
print("[四種生意] 前三種的比值刻意調成一樣"); rows = []
for name, (k, q, v) in biz.items(): p = back(k, q, v); rows.append([name, f"{k:,.0f}", pct(q), f"{v:,.0f}", f"{v / q / k:.1f}", f"{p} 個月" if p else "120 個月內回不來"])
table(rows, ["", "獲客成本", "月流失率", "每月毛利", "比值", "回收期"])

f = data.load("finance_monthly").set_index("month").loc[B]
def path(spend, k, q, v, months=60):                         # 每月固定花 spend 找客戶；回傳（現金用完的月份, 最低點）
    cust, cash, low, out = 0.0, float(f.cash_end), float(f.cash_end), None
    for t in range(1, months + 1):
        cust = cust * (1 - q) + spend / k; cash += cust * v - spend; low = min(low, cash)
        if out is None and cash < 0: out = t
    return out, low
print(f"[現金 {f.cash_end / 1e4:,.0f} 萬全部拿去找客戶] 假設現有客戶的毛利剛好付掉研發與管理"); rows = []
for name, b in biz.items():
    r = [name, f"{b[2] / b[1] / b[0]:.1f}"]
    for x in (1, 2): out, low = path(f.sales_marketing * x, *b); r += [f"第 {out} 個月用完" if out else "沒有用完", f"{low / 1e4:,.0f} 萬"]
    rows.append(r)
s = f.sales_marketing / 1e4; table(rows, ["", "比值", f"每月花 {s:.0f} 萬", "最低點", f"每月花 {2 * s:.0f} 萬", "最低點"])
