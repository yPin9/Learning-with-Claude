"""健康客戶數一個月的變化，拆成進和出；再估計「什麼都沒變」時它自己會晃多少。"""
import sys
import numpy as np
from star import panel
from pslib import data
from pslib.fmt import table

u = panel(); H = u.pivot(index="customer_id", columns="i", values="healthy"); j = len(data.MONTHS) - 1; a, b = H[j - 1], H[j]; yes, no = (lambda x: x == True), (lambda x: x == False)
f = {"月初健康": yes(a), "變回健康": no(a) & yes(b), "新客戶一來就健康": a.isna() & yes(b), "變不健康": yes(a) & no(b), "離開": yes(a) & b.isna(), "月底健康": yes(b)}; f = {k: int(v.sum()) for k, v in f.items()}
if f["月初健康"] + f["變回健康"] + f["新客戶一來就健康"] - f["變不健康"] - f["離開"] != f["月底健康"]: sys.exit("進出對不起來")
sign = {"變回健康": "+", "新客戶一來就健康": "+", "變不健康": "−", "離開": "−"}
print(f"[{data.MONTHS[-2]} → {data.LAST}]"); table([[k, f"{sign.get(k, '')}{v}"] for k, v in f.items()], ["", "家"])
print(f"  淨變動 {f['月底健康'] - f['月初健康']:+d}；進出加起來 {sum(f[k] for k in sign)} 家次")
L = H.loc[H[j].notna()].iloc[:, -6:].astype(float); p = L.mean(axis=1); sd = float(np.sqrt(2 * (p * (1 - p)).sum()))
if not sd > 0: sys.exit("算不出晃動")
print(f"[自己會晃多少] 假設每家客戶健康的機會就是它最近半年的比例，而且月與月之間各自擲骰子：")
print(f"  兩個月底相減的標準差約 {sd:.0f} 家，要超過 ±{2 * sd:.0f} 家才比較不像雜訊")
u = u.sort_values(["customer_id", "i"]); prev = u.groupby("customer_id").healthy.shift(1); w = u[prev.notna() & u.kept.notna()]; q = prev[w.index].astype(bool); k = w.kept.astype(float); now = u[(u.i == j) & prev.notna()]; pn = prev[now.index].astype(bool)
print("[連續兩個月一起看] 半年後還在的比例；右邊是現在有幾家"); table([[n, f"{k[m].mean():.0%}", int(m2.sum())] for n, m, m2 in (("兩個月都健康", w.healthy & q, now.healthy & pn), ("只有一個月健康", w.healthy != q, now.healthy != pn), ("兩個月都不健康", ~w.healthy & ~q, ~now.healthy & ~pn))], ["", "半年後還在", f"{data.LAST} 有幾家"])
