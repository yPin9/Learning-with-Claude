"""切夠多刀，總會有一群好看。先切沒有意義的，再切有名字的，最後換一半客戶驗證。"""
import itertools, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import numpy as np
import pandas as pd
from pslib import cohorts, data
from pslib.fmt import pct, table

c = data.customers(); age, dead = c.age.to_numpy(), c.churned.to_numpy(); CLINIC = cohorts.survival(c[c.segment == "診所"], 12)[12]

def km12(i):
    s = 1.0
    for t in range(1, 13):
        risk = (age[i] >= t).sum()
        if risk == 0: return np.nan
        s *= 1 - (dead[i] & (age[i] == t)).sum() / risk
    return s

r = np.random.default_rng(5); rows = []
for size in (92, 40, 20, 10):
    best = []
    for _ in range(200):
        p = r.permutation(len(c)); best.append(np.nanmax([km12(p[j:j + size]) for j in range(0, len(c) - size + 1, size)]))
    rows.append([f"{size} 家", len(c) // size, pct(np.median(best)), pct(max(best)), f"{int((np.array(best) >= CLINIC).sum())} 次"])
print(f"[用亂數分群 200 次，每次只留最好的一群] 滿 12 個月還在；全體 {pct(km12(np.arange(len(c))))}、診所 {pct(CLINIC)}")
table(rows, ["每群大小", "每次切幾群", "最好的一群：中位數", "200 次裡最高", "贏過診所"])

c["人數"] = pd.cut(c.staff, [0, 6, 10, 20, 9999], labels=["6 人以下", "7–10 人", "11–20 人", "21 人以上"]).astype(str); c["月份"] = c.start_month.str[5:] + " 月"
c["i"] = np.arange(len(c)); A, B = c[c.customer_id % 2 == 1], c[c.customer_id % 2 == 0]; found = []
for k in (2, 3):
    for cols in itertools.combinations(["industry", "channel", "plan", "billing", "人數", "月份"], k):
        for key, g in A.groupby(list(cols)):
            if len(g) < 15 or np.isnan(x := km12(g.i.to_numpy())): continue
            h = B[(B[list(cols)] == list(key)).all(axis=1)]; y = km12(h.i.to_numpy()) if len(h) >= 8 else np.nan
            if y == y and "連鎖" not in key and "診所" not in key: found.append((x, len(g), y, len(h), "×".join(key)))
if not found: sys.exit("沒有任何一群夠大，不能下結論")
found.sort(key=lambda z: (-z[0], -z[1])); top = found[:8]
print(f"[用真的欄位兩兩、三三組合] 奇數編號的客戶裡切出 {len(found)} 群，挑最好的 8 群，再看偶數編號的同一群")
table([[n, f"{pct(x, 0)}（{a}）", f"{pct(y, 0)}（{b}）"] for x, a, y, b, n in top], ["", "挑的時候", "換一半客戶"])
print(f"  8 群平均：{pct(np.mean([z[0] for z in top]), 0)} → {pct(np.mean([z[2] for z in top]), 0)}")
q = lambda d, s: pct(km12(d[d.segment == s].i.to_numpy()), 0); print("  事先定好的：" + "、".join(f"{s} {q(A, s)} → {q(B, s)}" for s in data.SEGMENTS))
