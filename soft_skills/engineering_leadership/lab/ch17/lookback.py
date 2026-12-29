"""2026-10-30 回看：開缺備忘裡的預測發生了嗎？承恩 09-30 離開之後，擔心的事有沒有發生？"""
import sys
from datetime import datetime as D
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from ellab.data import AI_DAY, between, hours, rows
from ellab.delivery import reviewer_share
from ellab.stats import median, wilson

items = [x for x in rows("work_items") if x["team"] == "派車隊"]
prs = [p for p in rows("prs") if p["team"] == "派車隊"]
for name, a, b in (("寫備忘時", AI_DAY, D(2026, 8, 7)), ("十月", D(2026, 10, 1), D(2026, 10, 31))):
    d = between(items, "finished", a, b)
    k = sum(x["type"] == "插單" for x in d)
    lo, hi = wilson(k, len(d))
    p = between(prs, "opened", a, b)
    share = reviewer_share(p)
    print(f"{name}  插單 {k}/{len(d)}＝{k / len(d):.0%}（95% 區間 {lo:.0%}～{hi:.0%}）｜每週做完 {len(d) / ((b - a).days / 7):.1f} 件｜等首次審查 {median(hours(x['opened'], x['first_review']) for x in p):.0f} 小時｜審查最多的人占 {share[0][1]:.0%}")
