"""沒有任何人變忠誠，平均流失率照樣下降。兩種人各 500 家，每家的流失率從頭到尾不變。"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from pslib.fmt import pct, table
from pslib import data

a, b, rows = 500.0, 500.0, []; HI, LO = .10, .01
for t in range(1, 25):
    lost = a * HI + b * LO
    if t in (1, 3, 6, 12, 18, 24): rows.append([f"第 {t} 個月", f"{a + b:,.0f}", pct(a / (a + b), 0), pct(lost / (a + b))])
    a, b = a * (1 - HI), b * (1 - LO)
print(f"[模擬] 易走的每月固定 {HI:.0%}，不易走的每月固定 {LO:.0%}"); table(rows, ["", "月初家數", "易走的占", "平均流失率"])
r1 = (500 * HI + 500 * LO) / 1000; real = (500 * (1 - HI) ** 24 + 500 * (1 - LO) ** 24) / 1000
print(f"  拿第 1 個月的 {pct(r1)} 往後推，滿 24 個月剩 {pct((1 - r1) ** 24, 0)}；實際剩 {pct(real, 0)}")

c = data.customers(); g = c[(c.promo == 0) & (c.billing == "月繳")]
print(f"[晴班] 月繳、非開年半價的 {len(g)} 家，依年資看每月流失率"); out = []
for lo, hi in ((1, 6), (7, 12), (13, 18), (19, 24), (25, 30)):
    one = lambda x: ((x.churned & x.age.between(lo, hi)).sum(), sum((x.age >= t).sum() for t in range(lo, hi + 1)))
    out.append([f"第 {lo}–{hi} 個月", *[f"{pct(d / n)}（{d}）" for d, n in (one(g), one(g[g.segment == '單店']))]])
table(out, ["", "全部（離開家數）", "只看單店"])
