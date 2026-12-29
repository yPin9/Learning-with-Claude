"""兩家 NRR 都是 112% 的公司；以及客群組成改變時，公司的 NRR 會自己動。"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from pslib import cohorts, data, unit
from pslib.fmt import pct, table

def run(keep, grow, years, slow_from=None):                  # keep：每年留下的收入比例；grow：每年擴張占年初收入
    x = 100.0
    for y in range(1, years + 1): x *= keep + (grow / 2 if slow_from and y >= slow_from else grow)
    return x
def stay(keep, years): return 100 * keep ** years
co = {"甲 很少人走": (.97, .15), "乙 走很多，留下的長很快": (.75, .37)}
if len({round(k + g, 6) for k, g in co.values()}) != 1: sys.exit("兩家的 NRR 不一樣，比較沒有意義")
print("[兩家 NRR 都是 112% 的公司] 從同一批客戶收 100 元開始"); rows = []
for n, (k, g) in co.items(): rows.append([n, pct(k, 0), pct(g, 0), f"{run(k, g, 3):.0f}", f"{stay(k, 3):.0f}", f"{pct(k + g / 2)}", f"{run(k, g, 5, 3):.0f}"])
table(rows, ["", "GRR", "擴張", "三年後收入", "原本的 100 還剩", "擴張減半後的 NRR", "第三年起減半，五年後"])

c = data.customers(); m = data.mrr_matrix(); v = {s: cohorts.revenue_retention(c[c.segment == s].customer_id, m=m)["nrr"] for s in data.SEGMENTS}; seg = c.set_index("customer_id").segment.reindex(m.index); rows = []
print("[每個區隔的 NRR 都停在 2026 年的水準，只有期初組成不同]")
for y in ("2024-12", "2025-12", data.LAST):
    w = m[y].groupby(seg).sum(); w = w / w.sum(); rows.append([y, *[pct(w[s], 0) for s in data.SEGMENTS], pct(sum(w[s] * v[s] for s in data.SEGMENTS))])
table(rows, ["期初", *[f"{s}占收入" for s in data.SEGMENTS], "推算的全公司 NRR"])
real = [(p, q, cohorts.revenue_retention(None, p, q, m)) for p, q in (("2024-12", "2025-12"), ("2025-12", data.LAST))]
print("[實際] " + "；".join(f"{p} → {q} NRR {pct(r['nrr'])}、GRR {pct(r['grr'])}（{r['base']} 家）" for p, q, r in real))
