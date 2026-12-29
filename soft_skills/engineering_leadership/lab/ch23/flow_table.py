"""五個隊的在製品、完成速度與週期時間，並用 Little 定律互相核對。"""
import sys
from datetime import datetime as D
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from ellab.data import AI_DAY, REVIEW_DAY, T1, TEAMS, between, hours, people, rows
from ellab.delivery import flow

Q3, Q4 = D(2026, 7, 1), D(2026, 10, 1)
print("[2026 年第三季]  平均在製品  每人手上  每週完成  插單占比  實際週期(天)  Little 推算(天)")
for t in TEAMS:
    f, n = flow(t, Q3, Q4), len(people(on=D(2026, 8, 15), team=t, ic=True))
    n = 6 if t == "派車隊" else n          # 人事表只記現況：宗翰 7/1 起是主管，不算工程師
    print(f"  {t}           {f['avg_wip']:5.1f}       {f['avg_wip'] / n:.1f}      {f['done_per_week']:.1f}       {f['interrupts']:4.0%}        {f['cycle_days']:4.1f}          {f['little_days']:4.1f}")

print("[派車隊]  在製品 ÷ 每天完成數 ＝ 週期")
for name, a, b in (("接手前半年", D(2025, 7, 1), T1), ("2/2～5/6", REVIEW_DAY, D(2026, 5, 7)), ("第三季", Q3, Q4), ("只看九月", D(2026, 9, 1), Q4), ("只看十月", Q4, D(2026, 11, 1))):
    f = flow("派車隊", a, b)
    print(f"  {name:<8}{f['avg_wip']:4.1f} ÷ {f['done_per_week'] / 7:.2f} ＝ {f['little_days']:4.1f} 天｜實際 {f['cycle_days']:4.1f} 天｜差 {f['little_days'] / f['cycle_days'] - 1:+.0%}")

prs = [p for p in between(rows("prs"), "deployed", AI_DAY, Q4) if p["team"] == "派車隊"]
s = [sum(hours(p[a], p[b]) for p in prs) for a, b in (("first_commit", "opened"), ("opened", "first_review"), ("first_review", "merged"), ("merged", "deployed"))]
wait = [hours(p["opened"], p["first_review"]) for p in prs]
weeks = (Q4 - AI_DAY).days / 7
print(f"[看板上沒有的佇列] 派車隊 5/18～9/30，{len(prs)} 個變更")
print(f"  從開始寫到上線的時間：在寫 {s[0] / sum(s):.0%}、等第一個人看 {s[1] / sum(s):.0%}、來回修改 {s[2] / sum(s):.0%}、等部署 {s[3] / sum(s):.0%}")
print(f"  每週送出 {len(prs) / weeks:.1f} 個 × 平均等 {sum(wait) / len(wait) / 24:.1f} 天 ＝ 隨時有 {len(prs) / weeks / 7 * sum(wait) / len(wait) / 24:.1f} 個躺著沒有人看")
