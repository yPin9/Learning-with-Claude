"""回看 2026-05-07 的決定：取消「核心模組都要承恩看過」。預測等待降到 12 小時以下，機率 70%。"""
import sys
from datetime import datetime as D, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from ellab.data import REVIEW_DAY, between, hours, rows
from ellab.delivery import reviewer_share
from ellab.stats import bootstrap, median

prs = [p for p in rows("prs") if p["team"] == "派車隊"]
start, back = D(2026, 5, 8), D(2026, 6, 18)
for name, a, b in (("決定之前", REVIEW_DAY, start), ("決定之後", start, back)):
    x = between(prs, "opened", a, b)
    w = [hours(p["opened"], p["first_review"]) for p in x]
    lo, hi = bootstrap(w)
    weeks = (b - a).days / 7
    print(f"{name}  等首次審查 {median(w):4.1f} 小時（95% 區間 {lo:.0f}～{hi:.0f}）｜每週送出 {len(x) / weeks:4.1f} 個｜承恩看了 {dict(reviewer_share(x))['P04']:.0%}")
hit = median(w) < 12
print(f"預測「低於 12 小時，70%」→ {'發生' if hit else '沒有發生'}；這一次的 Brier 分數 {(0.7 - hit) ** 2:.2f}（0 最好，說 50% 固定得 0.25）")
dep = [d for d in rows("deploys") if d["team"] == "派車隊"]
print("停損條件：部署失敗率連續三週高於 12%")
run = best = 0
for i in range(6):
    a = start + timedelta(days=7 * i)
    k = between(dep, "deployed", a, a + timedelta(days=7))
    bad = sum(d["failed"] for d in k)
    run = run + 1 if bad / len(k) > .12 else 0
    best = max(best, run)
    print(f"  {a:%m-%d} 起一週：{bad}/{len(k)}")
print(f"  最長連續 {best} 週 → {'觸發' if best >= 3 else '沒有觸發'}")
