"""業務折扣：季末比平常高多少、有沒有多成交、跟店數有沒有關係、簽下來之後每月讓掉多少。只有成交的客戶才有折扣紀錄。"""
import sys
from pathlib import Path
LAB = Path(__file__).resolve().parents[1]; sys.path[:0] = [str(LAB), str(LAB / "ch07"), str(LAB / "ch06")]
import numpy as np
from pslib import cohorts, data
from pslib.fmt import pct, table
from ci import ci, closed
from stores import LIST, live

qe = lambda s: s.str[5:].astype(int) % 3 == 0                 # 三、六、九、十二月
c = data.customers(); b = c[c.channel == "業務"].copy(); b["q"] = qe(b.start_month)
if len(b) < 30 or b.q.nunique() < 2: sys.exit("業務談成的客戶太少，或缺了季末／平常其中一邊，比不出來")
print(f"[業務談成的 {len(b)} 家] 每一家簽約時的折扣"); rows = []
for name, g in (("季末月", b[b.q]), ("其他月", b[~b.q])): rows.append([name, len(g), *[int((g.discount == x).sum()) for x in (0, .1, .2, .3)], pct(g.discount.mean())])
table(rows, ["", "家數", "沒折", "九折", "八折", "七折", "平均折扣"])
r = np.random.default_rng(13); x, y = b[b.q].discount.to_numpy(), b[~b.q].discount.to_numpy(); z = r.choice(x, (5000, len(x))).mean(1) - r.choice(y, (5000, len(y))).mean(1)
print(f"  差 {(x.mean() - y.mean()) * 100:.1f} 個百分點，95% 區間 {np.percentile(z, 2.5) * 100:.1f}～{np.percentile(z, 97.5) * 100:.1f}（重抽樣）；季末月占全年三分之一，成交占 {pct(len(x) / len(b), 0)}")
y4 = b.start_month.str[:4]; print("  每年分開看（季末／其他）：" + "、".join(f"{k} {pct(g[g.q].discount.mean(), 0)}／{pct(g[~g.q].discount.mean(), 0)}" for k, g in b.groupby(y4)))
d = closed(); d["q"] = qe(d.close_month); print("[結案的連鎖商機] 季末有沒有比較會贏"); rows = []
for name, g in (("季末月", d[d.q]), ("其他月", d[~d.q])): w = int((g.result == "贏").sum()); lo, hi = ci(w, len(g)); rows.append([name, len(g), w, f"{pct(w / len(g), 0)}（{lo:.0%}–{hi:.0%}）", f"{g.long.mean():.1f} 個月"])
table(rows, ["", "結案", "贏", "勝率（95% 區間）", "平均談多久"])

print("[折扣和店數] 每格是家數"); bins = [("2–4 店", 1, 4), ("5–8 店", 5, 8), ("9–15 店", 9, 15), ("16 店以上", 16, 99)]
table([[n, *[int((g.discount == x).sum()) or "·" for x in (0, .1, .2, .3)], pct(g.discount.mean())] for n, lo, hi in bins for g in [b[(b.industry != "診所") & b.stores.between(lo, hi)]]], ["", "沒折", "九折", "八折", "七折", "平均"])
print("[折扣深淺和後來有沒有離開]")
table([[f"{x:.0%}", len(g), int(g.churned.sum()), pct(cohorts.survival(g, 12)[-1], 0)] for x in (0, .1, .2, .3) for g in [b[b.discount == x]]], ["折扣", "家數", "已離開", "滿 12 月還在"])

L = live(); L["cut"] = L.plan.map(LIST) * L.discount; now, then = (L.cut * L.now).sum(), (L.cut * L.stores).sum()
print(f"[現有客戶每月讓掉的錢] 簽約時的店數算 {then:,.0f} 元，照現在的店數 {now:,.0f} 元（+{now / then - 1:.0%}），一年 {now * 12 / 1e4:,.0f} 萬")
g = L[L.segment == "連鎖"]; a = 1200 - (g.cut * g.now).sum() / g.now.sum(); pre = a * .85; fee = pre * data.PAY_RATE; srv = data.SERVICE["連鎖"] * len(g) / g.now.sum()
print("[一家連鎖門市一個月，從牌價走到口袋] 參加十一月年繳八五折的話"); table([["牌價", "1,200"], ["業務折扣（現有連鎖平均）", f"−{1200 - a:,.0f}"], ["年繳八五折", f"−{a - pre:,.0f}"], ["金流手續費", f"−{fee:,.0f}"], ["服務成本", f"−{srv:,.0f}"], ["留下", f"{pre - fee - srv:,.0f}（牌價的 {(pre - fee - srv) / 1200:.0%}）"]], ["", "元"])
