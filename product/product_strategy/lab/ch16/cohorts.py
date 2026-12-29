"""留存的四種算法、世代表、開年半價那一群，以及「流失率下降」拆開之後。"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import pandas as pd
from pslib import cohorts, data
from pslib.fmt import pct, table

c = data.customers(); LASTI = len(data.MONTHS) - 1
toy = pd.DataFrame({"age": [2, 3, 4, 6, 6], "churned": [True, False, True, False, True]})
print("[手算對照] 五家假客戶，撐過第 n 個月的比例：" + "、".join(f"{t} 月 {x:.3f}" for t, x in enumerate(cohorts.survival(toy, 6)) if t in (2, 3, 4, 6)))

def four(g):
    old = g[g.start_i <= LASTI - 12]; return [len(g), pct((~g.churned).mean()), pct((g.age >= 12).mean()), f"{pct(((~old.churned) | (old.age > 12)).mean())}（{len(old)}）", pct(cohorts.survival(g, 12)[12])]
print("[滿 12 個月還在，四種算法]")
table([["全部客戶", *four(c)], ["拿掉開年半價", *four(c[c.promo == 0])]], ["", "家數", "現在還在 ÷ 全部", "撐過 12 月 ÷ 全部", "只看來滿一年的", "存活曲線"])

t = cohorts.cohort_table(c); print("[世代表] 每一季來的客戶，滿 n 個月還在；— 是還沒到那個時間")
table([[k, int(r.n), *[pct(r[x], 0) for x in ("M1", "M3", "M6", "M12")]] for k, r in t.iterrows()], ["開始", "家數", "1 月", "3 月", "6 月", "12 月"])

p = c[c.promo == 1]; q = c[(c.promo == 0) & (c.segment == "單店") & (c.industry == "餐飲")]; a, b = cohorts.survival(p, 6), cohorts.survival(q, 6)
print(f"[開年半價 {len(p)} 家，和沒有折扣活動的單店餐飲 {len(q)} 家]")
table([[n, *[pct(x, 0) for x in s[1:]], *[pct(1 - s[i] / s[i - 1], 0) for i in (3,)]] for n, s in (("開年半價", a), ("同類非促銷", b))], ["", *[f"{i} 月" for i in range(1, 7)], "第 3 個月當月離開"])

f = {n: cohorts.monthly_churn(g).set_index("month") for n, g in (("全部", c), ("開年半價", p), ("其他客戶", c[c.promo == 0]))}
print("[月流失率] 當月離開 ÷ 月初客戶數，2026 年下半年")
table([[f"{int(m[5:])} 月", *[f"{pct(x.rate[m])}（{x.lost[m]}/{x.start[m]}）" for x in f.values()]] for m in data.MONTHS[-7:]], ["", *f])
avg = lambda x, i, j: x.lost[i:j].sum() / x.start[i:j].sum()
print("  6–8 月合計 → 10–12 月合計：" + "；".join(f"{n} {pct(avg(x, '2026-06', '2026-08'))} → {pct(avg(x, '2026-10', '2026-12'))}" for n, x in f.items()))
