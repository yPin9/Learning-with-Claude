"""問卷能公布到什麼程度：人數門檻、用減法還原、以及原始列有多容易認人。"""
import sys
from collections import Counter
from itertools import combinations
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from ellab.data import TEAMS, people
from trend import DATA, QDAY, QS, got

MIN = 5


def hidden(counts, floor=MIN):
    """哪些隊不公布。counts＝{隊: 份數}。先藏不到門檻的；藏起來的份數加起來仍不到門檻，再藏份數最少的一隊。

    回傳（只看門檻, 加上補藏）。只藏一隊等於沒藏：全公司減掉其他隊就算得回來。
    """
    if not counts or min(counts.values()) < 0:
        raise ValueError("沒有份數，不能決定要藏誰")
    first = {t for t, n in counts.items() if n < floor}
    more = set(first)
    while more and (len(more) == 1 or sum(counts[t] for t in more) < floor) and len(more) < len(counts):
        more.add(min((t for t in counts if t not in more), key=lambda t: counts[t]))
    return first, more


def recover(q, quarter, shown):
    """只用公布的東西（全公司平均、各隊平均與份數）反推沒公布的那些隊合起來的平均。"""
    total = [s[q] for s in DATA if s["quarter"] == quarter]
    rest = len(total) - sum(len(got(t, quarter, q)) for t in shown)
    left = np.mean(total) * len(total) - sum(np.mean(got(t, quarter, q)) * len(got(t, quarter, q)) for t in shown)
    return left / rest, rest


if __name__ == "__main__":
    print("[份數／人數（含主管）] " + "  ".join(QS))
    for t in TEAMS:
        print(f"  {t}   " + "    ".join(f"{len(got(t, k, 'q1'))}/{len(people(on=QDAY[k], team=t))}" + ("*" if len(got(t, k, 'q1')) < MIN else " ") for k in QS))
    print(f"  * 不到 {MIN} 份：{sum(len(got(t, k, 'q1')) < MIN for t in TEAMS for k in QS)} 格")
    n = {t: sum(len(got(t, k, 'q1')) for k in QS) for t in TEAMS}
    m = {t: sum(len(people(on=QDAY[k], team=t)) for k in QS) for t in TEAMS}
    print("  五季合計填答率：" + "、".join(f"{t} {n[t] / m[t]:.0%}" for t in TEAMS))
    q4 = {t: len(got(t, "2026Q4", "q3")) for t in TEAMS}
    first, more = hidden(q4)
    val, cnt = recover("q3", "2026Q4", [t for t in TEAMS if t not in first])
    print(f"[2026Q4] 只看門檻：不公布 {'、'.join(sorted(first))}")
    print(f"  用公布的數字相減 → {'、'.join(sorted(first))} q3＝{val:.2f}（{cnt} 份）；真正的答案 {np.mean(got('帳務隊', '2026Q4', 'q3')):.2f}")
    val, cnt = recover("q3", "2026Q4", [t for t in TEAMS if t not in more])
    print(f"  再多藏一隊（{'、'.join(sorted(more))}）→ 只算得出 {cnt} 份混在一起的 {val:.2f}")
    print("[原始列] 派車隊 2026Q1 的 7 份，知道其中幾題的答案就能鎖定一份？")
    team = [s for s in DATA if s["team"] == "派車隊" and s["quarter"] == "2026Q1"]
    for k in (1, 2, 3):
        rate = []
        for qs in combinations([f"q{i}" for i in range(1, 9)], k):
            c = Counter(tuple(s[q] for q in qs) for s in team)
            rate.append(sum(v == 1 for v in c.values()) / len(team))
        print(f"  知道 {k} 題：平均 {np.mean(rate):.0%} 的人只剩一份對得上")
