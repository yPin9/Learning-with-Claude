"""「派車隊變慢了」：同一件事，四種來源各說什麼。"""
import sys
from datetime import datetime as D
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from ellab.data import LAB, REVIEW_DAY, T1, between, rows
from ellab.delivery import STAGES, flow, reviewer_share, stages
from ellab.docs import questions, talk_share, turns

NOW = D(2026, 5, 7)
prs = [p for p in rows("prs") if p["team"] == "派車隊"]
old, new = between(prs, "deployed", D(2025, 7, 1), T1), between(prs, "deployed", REVIEW_DAY, NOW)
a, b = stages(old), stages(new)
print(f"[交付紀錄] 中位數，日曆小時；接手前 {len(old)} 個變更，2/2～5/6 {len(new)} 個")
for name in [s[0] for s in STAGES] + ["全程"]:
    print(f"  {name:<6}{a[name]:5.0f} → {b[name]:3.0f}")
x, y = flow("派車隊", D(2025, 7, 1), T1), flow("派車隊", REVIEW_DAY, NOW)
print(f"  插單占完成工作 {x['interrupts']:.0%} → {y['interrupts']:.0%}；平均在製品 {x['avg_wip']:.1f} → {y['avg_wip']:.1f}")
who, share = reviewer_share(between(prs, "opened", REVIEW_DAY, NOW))[0]
print(f"  審查最多的人 {who}（承恩）看了 {share:.0%}")

print("[問卷] 派車隊平均，1～5 分")
for q in ("2025Q4", "2026Q1"):
    r = [s for s in rows("survey") if s["quarter"] == q and s["team"] == "派車隊"]
    print(f"  {q}（{len(r)} 份） 一天內有人看 {sum(s['q2'] for s in r) / len(r):.1f}｜工作量撐得下去 {sum(s['q4'] for s in r) / len(r):.1f}｜一年後還在 {sum(s['q8'] for s in r) / len(r):.1f}")

print("[一對一] 同一個人，兩種開法")
for f in ("T01-chengen-status.md", "T02-chengen-followup.md"):
    ts = turns(LAB / "data/transcripts" / f)
    o, c = questions(ts, "你")
    print(f"  {f[:3]} 承恩說了 {talk_share(ts)['承恩']:.0%} 的字；你問了 {len(o)} 個開放式、{len(c)} 個封閉式問題")
