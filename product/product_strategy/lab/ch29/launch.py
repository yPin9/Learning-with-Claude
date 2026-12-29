"""出勤加購上線 26 週：同一份資料的三張圖（總量、依開始週、依使用週齡），用文字畫。"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from pslib import data
from pslib.fmt import bar, pct, table

u = data.load("launch_attendance"); u["cal"] = u.start_week + u.weeks_since; END = 25                  # 報告寫在第 25 週
if u.groupby("start_week").size().max() != 26: sys.exit("資料不是完整的 26 週")
total = u.groupby("cal").active_stores.sum(); fresh = u[u.weeks_since == 0].set_index("start_week").started
print("[圖一：總量] 每週有在用的店數"); [print(f"  第 {w:>2} 週  {total[w]:>3}  {bar(total[w], 210)}") for w in (3, 7, 11, 13, 15, 17, 19, 21, 23, 25)]


def rate(g, k):
    """滿 k 週的那些批次合在一起，第 k 週還在用的比例；還沒到的批次不算進分母。"""
    x = g[(g.weeks_since == k) & (g.cal <= END)]; return (x.active_stores.sum() / x.started.sum(), int(x.started.sum())) if len(x) else (float("nan"), 0)


print("[圖二：依開始週] 開始之後第幾週還在用；— 是到第 25 週還沒發生")
groups = [("1–2 週（試用名單）", 1, 2), ("3–6 週", 3, 6), ("7–10 週", 7, 10), ("11–14 週", 11, 14), ("15–18 週", 15, 18), ("19–22 週", 19, 22)]
full = lambda g, k: pct(rate(g, k)[0], 0) if g.start_week.max() + k <= END else "—"
table([[n, int(fresh.loc[a:b].sum()), *[full(u[u.start_week.between(a, b)], k) for k in (1, 4, 8, 12, 20)]] for n, a, b in groups], ["開始", "店數", "1 週", "4 週", "8 週", "12 週", "20 週"])
print("[圖三：依使用週齡] 所有批次合起來，用了 n 週之後還在用的比例（括號是看得到的店數）")
two = {"試用名單": u[u.source == "試用名單"], "一般客戶": u[u.source == "一般"]}
table([[f"{k} 週", *[f"{rate(g, k)[0]:.0%}（{rate(g, k)[1]}）" for g in two.values()], bar(rate(two["一般客戶"], k)[0], 1, 20)] for k in (1, 2, 4, 8, 12, 16, 20)], ["", *two, "一般客戶"])
now = u[u.cal == END]; beta = now[now.source == "試用名單"].active_stores.sum(); recent = now[(now.start_week >= END - 7)].active_stores.sum()
print(f"[第 {END} 週的 {total[END]} 家是誰] 試用名單 {beta}（{pct(beta / total[END], 0)}）、最近八週才開始的 {recent}（{pct(recent / total[END], 0)}）、其餘 {total[END] - beta - recent}")
a, b = fresh.loc[3:8], fresh.loc[18:25]; print(f"[新開始的] 第 3–8 週平均每週 {a.mean():.0f} 家，第 18–25 週平均 {b.mean():.0f} 家")
x = u[u.cal.isin((25, 26))].groupby(["cal", "source"]).active_stores.sum().unstack(); move = total.diff().loc[13:25].abs().max(); print(f"[第 26 週] 第 13 週到第 25 週，一週最多變動 {move:.0f} 家；第 26 週 {total[25]} → {total[26]}；試用名單 {x.loc[25, '試用名單']} → {x.loc[26, '試用名單']}、一般 {x.loc[25, '一般']} → {x.loc[26, '一般']}")
