"""用現在的速度反推：多久才到得了那個市場。新客與流失都取 2026 年、不含開年半價的客戶。"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from pslib import cohorts, data, unit
from pslib.fmt import pct, table

c = data.customers(); full = c[c.promo == 0]; live = c[~c.churned]; f = data.load("market_firms"); goal = f.registrations.sum() * .01
def speed(g):
    ch = cohorts.monthly_churn(g); ch = ch[ch.month >= "2026-01"]
    return (g.start_month >= "2026-01").sum() / 12, ch.lost.sum() / ch.start.sum()
def path(n0, new, churn, months):
    for _ in range(months): n0 = n0 * (1 - churn) + new
    return n0
rows, S = [], {}
for k in data.SEGMENTS:
    new, churn = speed(full[full.segment == k]); S[k] = (int((live.segment == k).sum()), new, churn)
    rows.append([k, S[k][0], f"{new:.1f}", pct(churn), *[f"{path(*S[k], m):,.0f}" for m in (24, 60)], f"{new / churn:,.0f}"])
tot = lambda m: sum(path(*v, m) for v in S.values())
print("[照 2026 年的速度走下去] 不含開年半價，速度與流失率都固定不變"); table([*rows, ["合計", len(live), f"{sum(v[1] for v in S.values()):.1f}", "", f"{tot(24):,.0f}", f"{tot(60):,.0f}", ""]],
      ["", "現在", "每月新客", "月流失", "24 個月後", "60 個月後", "天花板"])
year = next((m // 12 for m in range(12, 1201, 12) if tot(m) >= goal), None)
print(f"[簡報的 1%] {goal:,.0f} 家：" + (f"第 {year} 年到得了" if year else "照這個速度，一百年也到不了"))
n0, new, churn = S["單店"]
for label, a, b in [("每月新客加倍", new * 2, churn), ("流失率減半", new, churn / 2)]: print(f"  單店{label}：24 個月後 {path(n0, a, b, 24):,.0f} 家，天花板 {a / b:,.0f} 家")
L = data.load("finance_monthly").set_index("month").loc[data.LAST]
short = L[["hosting_payment_ai", "support", "sales_marketing", "rd", "admin"]].sum() - L.mrr - L.jobs_revenue
f["firms"] = f.registrations * (1 - f.no_employee_share) * f.shift_work_share; shop = f.industry.isin(["餐飲", "零售"]); mid = f.size_class == "5–29 人"; big = f.size_class == "30 人以上"
M = {"單店": f[shop & mid].firms.sum(), "連鎖": f[shop & big].firms.sum(), "診所": f[(f.industry == "診所") & (mid | big)].firms.sum()}; snap = unit.snapshot(); rows = []
for k, size in M.items():
    need = short / snap[k]["margin"]; t = next((m for m in range(1, 601) if path(*S[k], m) - S[k][0] >= need), None)
    rows.append([k, f"{size:,.0f}", f"{snap[k]['margin']:,.0f}", f"{need:,.0f}", pct((S[k][0] + need) / size), f"{t} 個月" if t else "到不了"])
print(f"[夠不夠大] 要補上每月短少的 {short / 1e4:.0f} 萬，只靠一個區隔的話"); table(rows, ["", "市場裡的公司", "每家每月毛利", "還要幾家", "等於市占", "照現在的速度"])
