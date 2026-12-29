"""從每家客戶的貢獻毛利，走到公司的損益。順便檢查每家成本有沒有把帳上的錢算完。"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from pslib import cohorts, data, unit
from pslib.fmt import table, wan

snap = unit.snapshot(); L = data.load("finance_monthly").set_index("month").loc[data.LAST]; c = data.customers()
unitm = sum(v["n"] * v["margin"] for v in snap.values()); covered = L.mrr * data.PAY_RATE + sum(v["n"] * data.SERVICE[k] for k, v in snap.items())
gap = L.hosting_payment_ai + L.support - covered; n = sum(v["n"] for v in snap.values())
steps = [("四個區隔的貢獻毛利合計", unitm), ("徵才收入", L.jobs_revenue), ("主機與客服：每家成本沒有涵蓋的", -gap), ("業務行銷", -L.sales_marketing), ("研發", -L.rd), ("管理", -L.admin)]
end = sum(x for _, x in steps); book = L.mrr + L.jobs_revenue - L[["hosting_payment_ai", "support", "sales_marketing", "rd", "admin"]].sum()
print("[2026-12，從客戶走到公司]"); table([*[[a, f"{x / 1e4:+,.1f}"] for a, x in steps], ["公司每月損益", f"{end / 1e4:+,.1f}"]], ["", "萬元"])
if abs(end - book) > 2: sys.exit("和財務表對不上")
print(f"[每家成本有沒有算完] 帳上主機、金流、AI 與客服 {wan(L.hosting_payment_ai + L.support, 1)}；每家成本加起來 {wan(covered, 1)}，少了 {wan(gap, 1)}")
cac = unit.allocate_cac("2026-01", data.LAST); rows = []
for k in data.SEGMENTS:
    s = cohorts.survival(c[c.segment == k], 36); f = lambda mg: unit.payback(cac[k], mg, s); a, b = snap[k]["margin"], snap[k]["margin"] - gap / n
    rows.append([k, f"{a:,.0f}", f(a) or "回不來", f"{b:,.0f}", f(b) or "回不來"])
print(f"  全部平均攤給 {n} 家，每家再扣 {gap / n:,.0f} 元："); table(rows, ["", "原本毛利", "回本月數", "補扣之後", "回本月數"])
