"""先驗選法：先拿先驗去造資料看，再看結論換不換。"""
import numpy as np

from common import P, posterior, stats, summary, txt

PRIORS = [("一般店 Beta(4, 26)", 4, 26), ("均勻 Beta(1, 1)", 1, 1), ("很固執 Beta(400, 2600)", 400, 2600), ("裝反了 Beta(26, 4)", 26, 4)]
rows = []
for name, a, b in PRIORS:
    d = stats.beta(a, b)
    rows.append([name, f"{d.mean():.0%}", f"{d.ppf(.025):.0%}～{d.ppf(.975):.0%}", f"{d.sf(.5):.1%}", f"{stats.betabinom(3, a, b).sf(1):.1%}"])
print("[還沒看資料，先驗自己說了什麼]\n" + txt.table(rows, ["先驗", "平均", "95% 的店在", "過半遲到的店", "3 單至少 2 遲"]))
data, rows = ((2, 3), (12, 48), (120, 480), (1_200, 4_800)), []
for name, a, b in PRIORS:
    row = [name]
    for k, n in data:
        d = stats.beta(a + k, b + n - k)
        row.append(f"{d.mean():.0%}（{d.ppf(.025):.0%}～{d.ppf(.975):.0%}）")
    rows.append(row)
print("[同一份資料、不同先驗] 後驗平均（中間 95%）\n" + txt.table(rows, ["先驗", "3 中 2", "48 中 12", "480 中 120", "4,800 中 1,200"]))
print("[把話說死的先驗] 認定遲到率不可能超過 30%")
for k, n in ((2, 3), (24, 48), (240, 480), (2_400, 4_800)):
    ll = k * np.log(P) + (n - k) * np.log1p(-P)
    m, lo, hi = summary(P, posterior(P, (P < 0.30) * 1.0, np.exp(ll - ll[P < 0.30].max())))
    print(f"  {n:>5,} 中 {k:>5,}（{k / n:.0%}）→ 平均 {m:.1%}，中間 95% 是 {lo:.1%}～{hi:.1%}")
