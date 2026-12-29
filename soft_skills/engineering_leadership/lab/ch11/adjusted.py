"""校準會議調了誰？五筆下調和「遠端或請過長假」重疊到什麼程度。"""
import sys
from collections import Counter
from math import comb
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from ellab.data import rows

P = {p["person_id"]: p for p in rows("people")}
CAL = [c for c in rows("calibration") if c["period"] == "2026H1"]
away = lambda i: P[i]["work_mode"] == "remote" or P[i]["leave_days_2026h1"] > 0
who = lambda i: P[i]["name"] if P[i]["name"].startswith("同事") else f"{P[i]['name']}（{i}）"


def avg(pid, role):
    xs = [r["score"] for r in rows("reviews") if r["period"] == "2026H1" and r["person_id"] == pid and r["rater_role"] == role]
    return sum(xs) / len(xs)


def at_least(k, group, drawn, total):
    """從 total 人裡隨機抽 drawn 人，至少 k 人落在大小為 group 的那一群的機率（超幾何分布，精確值）。"""
    return sum(comb(group, i) * comb(total - group, drawn - i) for i in range(k, min(group, drawn) + 1)) / comb(total, drawn)


if __name__ == "__main__":
    for h in ("2025H2", "2026H1"):
        c = [x for x in rows("calibration") if x["period"] == h]
        d = Counter("下調" if x["final"] < x["proposed"] else "上調" if x["final"] > x["proposed"] else "不變" for x in c)
        print(f"[{h}] {len(c)} 人：下調 {d['下調']}、上調 {d['上調']}、不變 {d['不變']}")
    dist = lambda k: "、".join(f"{s} 分 {sum(c[k] == s for c in CAL)} 人" for s in (4, 3, 2))
    print(f"[2026H1 等第] 會前 {dist('proposed')}｜會後 {dist('final')}")
    m = lambda team, k: np.mean([c[k] for c in CAL if c["team"] == team])
    print("[各隊平均等第] 會前→會後：" + "、".join(f"{t} {m(t, 'proposed'):.2f}→{m(t, 'final'):.2f}" for t in ("溫控隊", "帳務隊")) +
          f"；兩隊差距 {m('溫控隊', 'proposed') - m('帳務隊', 'proposed'):.2f}→{m('溫控隊', 'final') - m('帳務隊', 'final'):.2f}")
    down = [c for c in CAL if c["final"] < c["proposed"]]
    print("被下調的人          等第   主管平均 同事平均  上班方式與請假")
    for c in down:
        i, p = c["person_id"], P[c["person_id"]]
        why = "遠端" if p["work_mode"] == "remote" else f"請假 {p['leave_days_2026h1']} 天"
        print(f"  {who(i)}  {c['team']}  {c['proposed']}→{c['final']}   {avg(i, 'manager'):.2f}   {avg(i, 'peer'):.2f}   {why}")
    n, g = len(CAL), sum(away(c["person_id"]) for c in CAL)
    k = sum(away(c["person_id"]) for c in down)
    print(f"[重疊] {n} 人裡，遠端或請過長假的有 {g} 人；被下調的 {len(down)} 人裡有 {k} 人屬於這一群")
    print(f"  如果下調和上班方式無關，{len(down)} 人全部落在這 {g} 人裡的機率：{at_least(k, g, len(down), n):.3%}（約 {1 / at_least(k, g, len(down), n):,.0f} 分之一）")
    room = [c for c in CAL if c["proposed"] >= 3]
    gr = sum(away(c["person_id"]) for c in room)
    print(f"  只看會前拿 3 分以上、有得調的 {len(room)} 人：這一群有 {gr} 人，全部被下調；機率 {at_least(k, gr, len(down), len(room)):.4%}")
    r, hit = np.random.default_rng(11), 0
    flag = np.array([away(c["person_id"]) for c in CAL])
    for _ in range(200_000):
        hit += flag[r.permutation(n)[:len(down)]].all()
    print(f"  隨機重排 200,000 次：{hit} 次五人全中（{hit / 200_000:.3%}）")
    print("[換一種解釋] 會不會只是因為分數剛好在邊界？主管平均都是 3.50、提案都是 4 分的人：")
    for c in CAL:
        i = c["person_id"]
        if c["proposed"] == 4 and avg(i, "manager") == 3.5:
            print(f"  {who(i)}  {c['team']}  {P[i]['work_mode']:<6}  同事平均 {avg(i, 'peer'):.2f}  會後 {c['final']}")
    team = sorted(((avg(c["person_id"], "peer"), who(c["person_id"])) for c in CAL if c["team"] == "派車隊"), reverse=True)
    print("[派車隊同事平均] " + "、".join(f"{w} {s:.2f}" for s, w in team))
