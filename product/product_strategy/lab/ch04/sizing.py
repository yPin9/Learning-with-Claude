"""同一張登記表，一層一層扣，再換成四種「市場規模」。market_firms.csv 是虛構的，只能示範方法。
用法：python ch04/sizing.py [--percent]    --percent 模擬常見的錯：把 46% 填成 46"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from pslib import data
from pslib.fmt import pct, table

f = data.load("market_firms"); c = data.customers(); live = c[~c.churned]
MINE, SMALL, BIG = ["餐飲", "零售", "診所"], "1–4 人", "30 人以上"
if "--percent" in sys.argv: f[["no_employee_share", "shift_work_share"]] *= 100
if (f[["no_employee_share", "shift_work_share"]].max() > 1).any(): sys.exit("比例大於 1，表的單位弄錯了；不往下算")
f["emp"] = f.registrations * (1 - f.no_employee_share); f["shift"] = f.emp * f.shift_work_share; f["sites"] = f["shift"] * f.avg_sites
mine = f[f.industry.isin(MINE)]; big = mine[mine.size_class != SMALL]; fit = live[live.industry.isin(MINE) & (live.staff >= 5)]
layers = [("登記家數", "家", f.registrations.sum(), len(live)), ("有員工", "家", f.emp.sum(), len(live)), ("需要輪班", "家", f["shift"].sum(), len(live)),
          ("換成據點", "據點", f.sites.sum(), live.stores.sum()), ("只算餐飲、零售、診所", "據點", mine.sites.sum(), live[live.industry.isin(MINE)].stores.sum()),
          ("而且 5 人以上", "據點", big.sites.sum(), fit.stores.sum())]
print("[一層一層扣] 我們的據點用簽約時的店數")
table([[a, f"{x:,.0f}", u, pct(x / (layers[i - 1][2] if i else x), 0) if i != 3 else "換單位", f"{o:,}", pct(o / x, 2)] for i, (a, u, x, o) in enumerate(layers)],
      ["", "剩下", "單位", "是上一層的", "我們現有", "占"])

arpa = data.mrr_matrix()[data.LAST][live[live.segment == "單店"].customer_id].mean()
price = lambda r: 1490 if r.industry == "診所" else 1200 if r.size_class == BIG else arpa
hours, wage, share = 40 * 52 / 12 / 60, 250, .3                       # V02 每週省 40 分鐘；時薪與願意分出來的比例是假設
sizes = [("簡報：登記家數 × 標準牌價", f.registrations.sum() * 1490), ("由上往下，扣到需要輪班的據點 × 標準牌價", f.sites.sum() * 1490),
         ("由下往上：5 人以上的三個行業 × 實際收得到的價格", sum(r.sites * price(r) for r in big.itertuples())),
         (f"由價值推：同一批據點 × 每月省 {hours:.1f} 小時 × {wage} 元 × {share:.0%}", big.sites.sum() * hours * wage * share)]
print("[四種市場規模] 一年"); table([[a, f"{v * 12 / 1e8:.1f} 億", f"{sizes[0][1] / v:.0f} 分之一" if v != sizes[0][1] else "1"] for a, v in sizes], ["", "金額", "是簡報的"])
print(f"  對照：晴班現在一年的月費是 {data.mrr_matrix()[data.LAST].sum() * 12 / 1e8:.2f} 億")

k = f[f.industry.isin(["餐飲", "零售"]) & (f.size_class == BIG)]; ours = live[(live.segment == "連鎖") & live.industry.isin(["餐飲", "零售"])]
print(f"[連鎖有多少家] 餐飲與零售、30 人以上、需要輪班：最多 {k['shift'].sum():,.0f} 家公司、{k.sites.sum():,.0f} 個據點；我們有 {len(ours)} 家（{pct(len(ours) / k['shift'].sum())}）、{ours.stores.sum()} 店（{pct(ours.stores.sum() / k.sites.sum())}）")
