"""主管的鬆緊：把主管給的分數和同事給的比，再看「校正」會改變誰。"""
import sys
from collections import Counter
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from ellab.data import rows

reviews, cal = rows("reviews"), rows("calibration")
name = {p["person_id"]: p["name"] for p in rows("people")}


def avg(period, pid, role):
    return np.mean([r["score"] for r in reviews if (r["period"], r["person_id"], r["rater_role"]) == (period, pid, role)])


for c in cal:
    c["boss"], c["peer"] = avg(c["period"], c["person_id"], "manager"), avg(c["period"], c["person_id"], "peer")
now = [c for c in cal if c["period"] == "2026H1"]
gap = {}
print("[主管減同事] 兩期合計；提案是校準會議之前主管送出的等第")
print("主管    隊      人次   主管    同事    差距    2026H1 提案")
for m in ("P18", "P11", "P30", "P03", "P24"):
    g, h = [c for c in cal if c["manager_id"] == m], [c for c in now if c["manager_id"] == m]
    gap[m] = np.mean([c["boss"] - c["peer"] for c in g])
    n = Counter(c["proposed"] for c in h)
    print(f"{name[m]:<4}  {h[0]['team']}  {len(g):>3}   {np.mean([c['boss'] for c in g]):.2f}   {np.mean([c['peer'] for c in g]):.2f}   {gap[m]:+.2f}   " + " ".join(f"{k} 分 {n[k]} 人" for k in sorted(n, reverse=True)))

mid = np.mean(list(gap.values()))
print("[假設差距全是鬆緊] 每位主管的分數扣掉自己的差距，再補回五位主管的平均")
changed = []
for c in now:
    c["adj"] = c["boss"] - gap[c["manager_id"]] + mid
    new = int(np.clip(round(c["adj"]), 1, 5))
    if new != c["proposed"]:
        changed.append((c["team"], c["proposed"], new))
print(f"  {len(now)} 人裡有 {len(changed)} 人的等第會變：" + "；".join(f"{t} {a}→{b} {n} 人" for (t, a, b), n in sorted(Counter(changed).items())))
top = lambda key: Counter(c["team"] for c in sorted(now, key=lambda c: -c[key])[:10])
for label, key in (("校正前", "boss"), ("校正後", "adj")):
    t = top(key)
    print(f"  {label}的前十名：" + "、".join(f"{k} {v}" for k, v in t.most_common()))
