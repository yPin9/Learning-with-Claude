"""遠端與其他人的比較：系統留下的痕跡（等審查、被指派審查）和人打的分數，分開看。

排列檢定的做法在 ch16/audit.py。只比「整段期間都在職」的工程師，一個人算一筆，不把變更數當成人數。
"""
import sys
from collections import Counter
from datetime import datetime as D
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "ch16"), str(ROOT / "ch11")]
from audit import permutation
from ellab.data import hours, rows

P = {p["person_id"]: p for p in rows("people")}
HALF = {"2026 上半年": (D(2026, 1, 1), D(2026, 7, 1), "2026H1"), "2026 下半年": (D(2026, 7, 1), D(2027, 1, 1), None)}


def staff(a, b):
    """整段期間都在職的工程師（不含主管）。"""
    return [i for i, p in P.items() if p["level"][0] == "E" and p["hired"] <= a and (p["left"] is None or p["left"] >= b)]


def traces(a, b, ids):
    pr = [p for p in rows("prs") if a <= p["opened"] < b]
    wait = [np.median([hours(p["opened"], p["first_review"]) for p in pr if p["author"] == i and p["first_review"]]) for i in ids]
    return wait, [sum(p["reviewer"] == i for p in pr) for i in ids], [sum(p["author"] == i for p in pr) for i in ids]


def score(period, ids, role):
    out = [[r["score"] for r in rows("reviews") if r["period"] == period and r["person_id"] == i and r["rater_role"] == role] for i in ids]
    if not all(out): raise ValueError("有人沒有評分")
    return np.array([np.mean(x) for x in out])


def line(name, v, g, team):
    v, m = np.asarray(v, float), np.asarray(g)
    d, p = permutation(v, g, team)
    print(f"  {name}：遠端 {v[m].mean():.2f}、其他 {v[~m].mean():.2f}｜差 {d:+.2f}｜運氣 {p:.1%}")


def detectable(v, g, power=.8, n=400, seed=28):
    """真的差多少，才有八成機會被看到（運氣低於 5%）？把遠端那一群整群往上加，重抽別人的值來試。"""
    r, v, m = np.random.default_rng(seed), np.asarray(v, float), np.asarray(g)
    for add in np.arange(1, 61) * .05 * v.mean():
        hit = 0
        for _ in range(n):
            x = r.choice(v, len(v)) + add * m
            a, b = x[m], x[~m]
            se = np.sqrt(a.var(ddof=1) / len(a) + b.var(ddof=1) / len(b))
            hit += abs(a.mean() - b.mean()) > 2.2 * se if se else True
        if hit / n >= power: return add
    raise ValueError("試到平均的三倍還是看不出來")


if __name__ == "__main__":
    for name, (a, b, period) in HALF.items():
        ids = staff(a, b)
        g, team = [P[i]["work_mode"] == "remote" for i in ids], [P[i]["team"] for i in ids]
        print(f"[{name}] 遠端 {sum(g)} 人、其他 {len(g) - sum(g)} 人；「運氣」是只在同一隊裡重排標籤，差距仍至少這麼大的比例")
        wait, given, made = traces(a, b, ids)
        line("送出的變更，等第一次有人看（小時）", wait, g, team)
        line("被指派審查（次）", given, g, team)
        line("送出變更（個）", made, g, team)
        if period:
            m, e = score(period, ids, "manager"), score(period, ids, "peer")
            line("主管給的分數", m, g, team); line("同事給的分數", e, g, team); line("主管減同事", m - e, g, team)
        else:
            print(f"  [看得出多大的差] 遠端要多等 {detectable(wait, g):.0f} 小時以上，才有八成機會看得到（平均 {np.mean(wait):.0f} 小時）")
    ids = staff(*HALF["2026 下半年"][:2])
    for t, f in (("遠端", True), ("其他", False)):
        x = [P[i] for i in ids if (P[i]["work_mode"] == "remote") == f]
        print(f"[誰在這一群] {t}：" + "、".join(f"{k} {n}" for k, n in sorted(Counter(p["level"] for p in x).items())) + "｜" + "、".join(f"{k} {n}" for k, n in Counter(p["role"] for p in x).most_common()))
