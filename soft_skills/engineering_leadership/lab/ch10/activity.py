"""派車隊 2026 上半年：如果用工具算得出來的數字排名次，會排出什麼。"""
import sys
from datetime import datetime as D
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from scipy.stats import spearmanr
from ellab.data import T2, between, people, rows

START, KEYS = D(2026, 1, 1), ("變更", "行數", "替別人看")
prs, reviews = rows("prs"), rows("reviews")
table = []
for p in people(on=D(2026, 6, 30), team="派車隊", ic=True):
    pid = p["person_id"]
    mine = [x for x in between(prs, "opened", START, T2) if x["author"] == pid]
    seen = [x for x in between(prs, "first_review", START, T2) if x["reviewer"] == pid]
    s = [r["score"] for r in reviews if r["period"] == "2026H1" and r["person_id"] == pid and r["rater_role"] == "manager"]
    table.append(dict(name=p["name"], level=p["level"], 變更=len(mine), 行數=sum(x["lines"] for x in mine), 替別人看=len(seen), score=sum(s) / len(s)))
rank = {k: {t["name"]: i + 1 for i, t in enumerate(sorted(table, key=lambda t: -t[k]))} for k in KEYS}
print("[派車隊 2026H1] 括號是在七個人裡的名次")
print("名字    職級   送出變更     改動行數     替別人看     主管四面向平均")
for t in sorted(table, key=lambda t: -t["行數"]):
    print(f"{t['name']}    {t['level']}  " + "  ".join(f"{t[k]:>6}（{rank[k][t['name']]}）" for k in KEYS) + f"    {t['score']:.2f}")
print("和主管評分的等級相關（n = 7，只看方向）：" + "｜".join(f"{k} {spearmanr([t[k] for t in table], [t['score'] for t in table]).statistic:+.2f}" for k in KEYS))
