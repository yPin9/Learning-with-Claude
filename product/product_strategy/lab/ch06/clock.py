"""商機談了多久：時間花在誰身上，以及「談到第幾個月就停」會賠掉什麼。"""
from ci import ci, closed
from pslib import data
from pslib.fmt import pct, table

d = closed(); tot = d.long.sum(); R = ["贏", "輸給競品", "沒有決定"]
print("[時間花在哪裡]"); table([[k, len(x), f"{x.long.mean():.1f}", int(x.long.max()), int(x.long.sum()), pct(x.long.sum() / tot, 0)] for k in R for x in [d[d.result == k]]], ["結果", "筆數", "平均幾個月", "最長", "合計月數", "占時間"])
sp = data.load("acquisition_spend"); w = sp[(sp.month >= "2026-01") & (sp["item"] == "業務人員薪資")].amount.sum(); y = d[d.close_month >= "2026-01"]; q = y[y.result == "沒有決定"].long.sum() / y.long.sum()
print(f"  2026 年業務薪資 {w / 1e4:.0f} 萬，照結案商機的月數分，約 {w * q / 1e4:.0f} 萬花在沒有決定的單上（假設每筆每月花一樣多時間）")
print("[談滿幾個月還沒結案就停]"); rows = []
for t in (3, 4, 5, 6, 7):
    x = d[d.long > t]; win = int((x.result == "贏").sum()); rows.append([f"滿 {t} 個月", len(x), win, f"{pct(ci(win, len(x))[0], 0)}–{pct(ci(win, len(x))[1], 0)}", int((x.long - t).sum()), pct((x.long - t).sum() / tot, 0)])
table(rows, ["停在", "還沒結案", "其中後來贏的", "贏的機率區間", "省下月數", "占全部時間"])
for a, x in [("2025 年結案", d[d.close_month < "2026"]), ("2026 年結案", d[d.close_month >= "2026"])]: print(f"  {a}：贏的最長談了 {x[x.result == '贏'].long.max()} 個月；談超過 6 個月的 {int((x.long > 6).sum())} 筆，贏 {int(((x.long > 6) & (x.result == '贏')).sum())} 筆")
o = data.load("deals"); o = o[o.result == "進行中"]; k = {m: i for i, m in enumerate(data.MONTHS)}; age = o.open_month.map(lambda m: len(data.MONTHS) - 1 - k[m])
print(f"[進行中的 {len(o)} 筆] 已經談超過 6 個月的 {int((age > 6).sum())} 筆：{'、'.join(o[age > 6].deal_id)}")
