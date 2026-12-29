"""五個隊的五個 DORA 指標，連同分母與區間。期間：2026 年下半年。"""
import sys
from datetime import datetime as D
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from ellab.data import T2, TEAMS, between, hours, rows
from ellab.delivery import dora
from ellab.stats import bootstrap, wilson

A, B = T2, D(2027, 1, 1)
prs = rows("prs")
print("[吞吐]    變更前置時間（中位小時，95% 區間）  每週部署  恢復時間（中位分鐘）")
for t in TEAMS:
    d = dora(t, A, B)
    lo, hi = bootstrap([hours(p["first_commit"], p["deployed"]) for p in between(prs, "deployed", A, B) if p["team"] == t])
    k = round(d["fail_rate"] * d["n_deploys"])
    rec = f"{d['recovery_min']:.0f}（{k} 次）" if d["recovery_min"] is not None else "沒有失敗，算不出來"
    print(f"  {t}  {d['lead_time_h']:4.0f}（{lo:.0f}～{hi:.0f}）                    {d['deploys_per_week']:4.1f}     {rec}")
print("[不穩定]  變更失敗率（次數，95% 區間）      部署返工率")
for t in TEAMS:
    d = dora(t, A, B)
    n = d["n_deploys"]; k, w = round(d["fail_rate"] * n), round(d["rework_rate"] * n)
    lo, hi = wilson(k, n)
    print(f"  {t}  {k / n:4.0%}（{k}/{n}，{max(0, lo):.0%}～{hi:.0%}）{'':<8}{w / n:4.0%}（{w}/{n}）")
print("[派車隊] 承恩 09-30 離職前後")
for name, a, b in (("第三季", A, D(2026, 10, 1)), ("第四季", D(2026, 10, 1), B)):
    d = dora("派車隊", a, b)
    k, w = round(d["fail_rate"] * d["n_deploys"]), round(d["rework_rate"] * d["n_deploys"])
    print(f"  {name}  前置 {d['lead_time_h']:.0f} 小時｜每週 {d['deploys_per_week']:.1f} 次｜恢復 {d['recovery_min']:.0f} 分鐘｜失敗 {k}/{d['n_deploys']}｜返工 {w}/{d['n_deploys']}")
