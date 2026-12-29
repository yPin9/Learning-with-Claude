"""承恩要走了：派車隊缺的到底是什麼？2026-08-07 能看到的資料。"""
import sys
from collections import Counter, defaultdict
from datetime import datetime as D
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from ellab.data import AI_DAY, between, rows
from ellab.delivery import reviewer_share, stages

A, B = AI_DAY, D(2026, 8, 7)
weeks = (B - A).days / 7
done = [x for x in between(rows("work_items"), "finished", A, B) if x["team"] == "派車隊"]
days = defaultdict(float)
for x in done:
    days[x["type"]] += x["est_days"]
n, total = Counter(x["type"] for x in done), sum(days.values())
print(f"[做完的工作] 派車隊 {A:%m-%d}～08-06，{len(done)} 件，每週 {len(done) / weeks:.1f} 件、{total / weeks:.1f} 個估計人日")
for t, k in n.most_common():
    print(f"  {t:<4}{k:3d} 件 {k / len(done):4.0%}｜占估計人日 {days[t] / total:4.0%}")

prs = [p for p in between(rows("prs"), "opened", A, B) if p["team"] == "派車隊"]
wrote, reviewed = Counter(p["author"] for p in prs), dict(reviewer_share(prs))
print(f"[變更] {len(prs)} 個。承恩寫了 {wrote['P04'] / len(prs):.0%}，審查了 {reviewed['P04']:.0%}；審查第二多的人 {sorted(reviewed.values())[-2]:.0%}")
s = stages([p for p in prs if p["deployed"]])
print("[時間花在哪] 中位數小時：" + "、".join(f"{k} {v:.0f}" for k, v in s.items()))
