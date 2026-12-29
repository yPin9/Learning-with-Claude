"""停損條件的誤觸與漏接：連續三週高於 12%，在每週只部署幾次的隊上會怎樣。"""
import sys
from datetime import datetime as D, timedelta
from pathlib import Path

import numpy as np
from scipy.stats import binom

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from ellab.data import REVIEW_DAY, between, hours, rows
from ellab.stats import median

START = D(2026, 5, 8)
dep = [d for d in rows("deploys") if d["team"] == "派車隊" and d["kind"] == "planned"]  # 補救部署是失敗造成的，不放進分母
prs = [p for p in rows("prs") if p["team"] == "派車隊"]


def streak(p, n, weeks, run=3):
    """每週 n 次、每次失敗率 p；weeks 週內出現「連續 run 週都至少壞一次」的機率。"""
    bad = 1 - (1 - p) ** n
    at = [1.0] + [0.0] * run  # at[i]＝目前連續 i 週；at[run] 是已觸發
    for _ in range(weeks):
        new = [sum(at[:run]) * (1 - bad)] + [at[i] * bad for i in range(run)]
        new[run] += at[run]
        at = new
    return bad, at[run]


old = between(dep, "deployed", D(2025, 7, 1), START)
new = between(dep, "deployed", START, START + timedelta(weeks=6))
f0, f1 = sum(d["failed"] for d in old), sum(d["failed"] for d in new)
print(f"[事實] 計畫部署失敗：改規則前 {f0}/{len(old)} = {f0 / len(old):.0%}；改規則後六週 {f1}/{len(new)} = {f1 / len(new):.0%}")
print("[門檻是假的] 一週壞一次，失敗率是 " + "、".join(f"{n} 次→{1 / n:.0%}" for n in (3, 4, 5, 9)))
print("[原本的條件] 六週內觸發的機率     每週 3 次   4 次   5 次")
for name, p in (("沒變（7%）", .07), ("變差一倍（14%）", .14), ("變差兩倍（21%）", .21)):
    print(f"  {name:<12}" + "".join(f"{streak(p, n, 6)[1]:9.0%}" for n in (3, 4, 5)))
print(f"  每週 3 次、一切正常，掛著不收：半年 {streak(.07, 3, 26)[1]:.0%}，一年 {streak(.07, 3, 52)[1]:.0%} 會響")
print("[改成累計] 六週 18 次計畫部署，壞 k 次就停     沒變   差一倍   差兩倍")
for k in (2, 3, 4, 5):
    print(f"  k = {k}" + " " * 32 + "".join(f"{1 - binom.cdf(k - 1, 18, p):8.0%}" for p in (.07, .14, .21)))

print("[換一個訊號] 第三週結束，等首次審查的中位數還高於 15 小時就停下來查")
check = START + timedelta(weeks=3)
base = [hours(p["opened"], p["first_review"]) for p in between(prs, "opened", REVIEW_DAY, START)]
now = [p for p in between(prs, "opened", START, check)]
w = [hours(p["opened"], min(p["first_review"] or check, check)) for p in now]  # 還沒人看的，算到今天為止
r = np.random.default_rng(1)
m = np.median(r.choice(base, (20000, len(now))), axis=1)
print(f"  規則沒有效果時會停下來的機率 {np.mean(m > 15):.0%}；真的降到 12 小時卻被誤停的機率 {np.mean(m * 12 / median(base) > 15):.0%}")
print(f"  {check:%m-%d} 實際：{len(now)} 個變更，中位數 {median(w):.1f} 小時 → {'停下來查' if median(w) > 15 else '繼續'}（比回看日早 {(D(2026, 6, 18) - check).days} 天）")
