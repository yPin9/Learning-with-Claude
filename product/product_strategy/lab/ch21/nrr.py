"""淨收入留存（NRR）：同一批資料的幾種算法、四個區隔、擴張從哪裡來、集中在幾家。"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import numpy as np
from pslib import cohorts, data
from pslib.fmt import pct, table

A, B = "2025-12", data.LAST; c = data.customers(); m = data.mrr_matrix(); e = data.load("mrr_events"); e = e[e.month > A]; base = m.index[m[A] > 0]; a, b = m.loc[base, A], m.loc[base, B]; S0 = a.sum()
r = cohorts.revenue_retention(None, A, B, m); inb = e[e.customer_id.isin(base)]; t = inb.groupby("type").mrr_delta.sum()
print(f"[手算] {A} 的 {len(base)} 家"); table([["期初 MRR", f"{S0:,.0f}"], ["＋ 擴張", f"{t['expansion']:+,}"], ["− 減少", f"{t['contraction']:+,}"], ["− 流失", f"{t['churn']:+,}"], ["期末 MRR，只算同一批人", f"{b.sum():,.0f}"]], ["", "元"])
if abs(S0 + t.sum() - b.sum()) > 5: sys.exit("擴張、減少、流失加起來對不上期末，這個 NRR 不能用")
def flow(x): return 1 + x[x.type != "new"].mrr_delta.sum() / S0
chain, chain0 = 1.0, 1.0
for i in range(data.MONTHS.index(A) + 1, data.MONTHS.index(B) + 1):           # 每月的淨留存連乘：分母每個月換成當時所有客戶
    x = e[(e.month == data.MONTHS[i]) & (e.type != "new")]; s = m[data.MONTHS[i - 1]].sum(); chain *= 1 + x.mrr_delta.sum() / s; chain0 *= 1 + x[x.cause != "優惠到期"].mrr_delta.sum() / s
print("[同一家公司的幾種「淨留存」]")
table([["NRR：期初那批人，期末 ÷ 期初", pct(r["nrr"])], ["GRR：同上，每家最多算到期初金額", pct(r["grr"])], ["只算倖存者：分母拿掉已離開的", pct(r["survivors_only"])], ["只加不減：（期初＋擴張）÷ 期初", pct(1 + t["expansion"] / S0)],
       ["全年流量：分子混進今年才來的客戶", pct(flow(e))], ["每月淨留存連乘", pct(chain)], ["　同上，拿掉優惠到期", pct(chain0)]], ["算法", "結果"])
x = e[e.type == "expansion"]; k = x.groupby("cause").mrr_delta.sum(); print(f"[{A} 之後的全部擴張 {k.sum():,} 元] " + "、".join(f"{n} {v:,}（{pct(v / k.sum(), 0)}）" for n, v in k.sort_values(ascending=False).items()))
k = inb[inb.type == "expansion"].groupby("cause").mrr_delta.sum(); print(f"[其中屬於期初那批人 {k.sum():,} 元] " + "、".join(f"{n} {v:,}（{pct(v / k.sum(), 0)}）" for n, v in k.sort_values(ascending=False).items()))

g = np.random.default_rng(21); seg = c.set_index("customer_id").segment.loc[base]; rows = []
for s in data.SEGMENTS:
    p, q = a[seg == s].to_numpy(), b[seg == s].to_numpy(); j = g.integers(0, len(p), (4000, len(p))); z = q[j].sum(1) / p[j].sum(1); v = cohorts.revenue_retention(c[c.segment == s].customer_id, A, B, m)
    rows.append([s, len(p), pct(p.sum() / S0, 0), pct(v["grr"]), pct(v["nrr"]), f"{pct(np.percentile(z, 2.5), 0)}–{pct(np.percentile(z, 97.5), 0)}", f"{(q > p).sum()}／{(q == p).sum()}／{((q < p) & (q > 0)).sum()}／{(q == 0).sum()}"])
print("[四個區隔] 區間是重抽樣 4,000 次"); table(rows, ["", "期初家數", "占期初收入", "GRR", "NRR", "NRR 的 95% 區間", "變多／不變／變少／離開"])
L = base[seg == "連鎖"]; d = (b - a).loc[L].sort_values(ascending=False); f = lambda ids: pct(b.loc[ids].sum() / a.loc[ids].sum())
top = a.loc[L].idxmax(); gone = b.copy(); gone[top] = 0
print(f"[連鎖 {len(L)} 家，動一家會怎樣] 原本 {f(L)}；拿掉加最多的一家 {f(d.index[1:])}；拿掉加最多的五家 {f(d.index[5:])}；如果期初最大的那家離開 {pct(gone.loc[L].sum() / a.loc[L].sum())}")
