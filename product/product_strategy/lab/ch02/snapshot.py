"""同一年，兩種瀑布：逐筆加總，以及只比兩個月底的餘額。"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from pslib import data
from pslib.fmt import table

m = data.mrr_matrix(); a, b = m["2025-12"], m[data.LAST]; c = data.customers()
e = data.load("mrr_events"); e = e[e.month >= "2026-01"]; ev = lambda t: (e[e.type == t].mrr_delta.sum(), e[e.type == t].customer_id.nunique())
was, isn = a > 0, b > 0
snap = {"new": (b[~was].sum(), (~was & isn).sum()), "expansion": ((b - a)[was & (b > a)].sum(), (was & (b > a)).sum()),
        "contraction": ((b - a)[was & isn & (b < a)].sum(), (was & isn & (b < a)).sum()), "churn": (-a[was & ~isn].sum(), (was & ~isn).sum())}
rows = [[n, *[f"{x:+,}（{k} 家）" for x, k in (ev(t), snap[t])]] for t, n in [("new", "新增"), ("expansion", "擴張"), ("contraction", "減少"), ("churn", "流失")]]
net = [sum(ev(t)[0] for t in snap), sum(v[0] for v in snap.values())]
table([*rows, ["淨變動", *[f"{x:+,}" for x in net]]], ["2026 年", "逐筆加總", "比兩個月底"])
if net[0] != net[1]: sys.exit("兩種算法的淨變動不同，資料有問題")
g = c[(c.start_month >= "2026-01") & c.churned]
print(f"  右邊看不到的人：2026 年來、2026 年走的 {len(g)} 家，其中開年半價 {int(g.promo.sum())} 家")
