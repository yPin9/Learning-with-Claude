"""問卷分數變了，還是抽樣在晃？派車隊三季，加上年底全公司一次看完的版本。"""
import sys
from datetime import datetime as D
from itertools import product
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from ellab.data import TEAMS, people, rows
from ellab.stats import bootstrap

QDAY = {"2025Q4": D(2025, 12, 15), "2026Q1": D(2026, 3, 16), "2026Q2": D(2026, 6, 15), "2026Q3": D(2026, 9, 14), "2026Q4": D(2026, 12, 14)}
QS = list(QDAY)
SHORT = {"q2": "一天內有人看", "q3": "說壞消息不吃虧", "q4": "工作量撐得下去"}
DATA = rows("survey")


def got(team, quarter, q):
    return [s[q] for s in DATA if s["team"] == team and s["quarter"] == quarter]


def permute(a, b, n=20000, seed=9):
    """把兩季的答案混在一起重新分成兩堆，差距至少這麼大的比例（雙尾）。"""
    a, b = np.asarray(a, float), np.asarray(b, float)
    if a.size == 0 or b.size == 0:
        raise ValueError("有一組是空的")
    r, pool, gap = np.random.default_rng(seed), np.concatenate([a, b]), abs(a.mean() - b.mean())
    hit = sum(abs((p := r.permutation(pool))[:a.size].mean() - p[a.size:].mean()) >= gap - 1e-9 for _ in range(n))
    return hit / n


if __name__ == "__main__":
    print("[派車隊] 平均（95% 重抽區間）；份數／隊上含主管的人數")
    print("  題目             " + "".join(f"{q} {len(got('派車隊', q, 'q3'))}/{len(people(on=QDAY[q], team='派車隊'))}        " for q in QS[:3]))
    for q, name in SHORT.items():
        cells = []
        for k in QS[:3]:
            x = got("派車隊", k, q)
            lo, hi = bootstrap(x, np.mean)
            cells.append(f"{np.mean(x):.2f}（{lo:.1f}～{hi:.1f}）")
        p = permute(got("派車隊", QS[0], q), got("派車隊", QS[2], q))
        print(f"  {q} {name:<8} " + "  ".join(cells) + f"  頭尾差 {np.mean(got('派車隊', QS[2], q)) - np.mean(got('派車隊', QS[0], q)):+.2f}，洗牌也有這麼大 {p:.0%}")
    print("  q3 每一份的答案：" + "｜".join(" ".join(map(str, sorted(got("派車隊", k, "q3")))) for k in QS[:3]))
    r, pool = np.random.default_rng(3), np.array(sum((got("派車隊", k, "q3") for k in QS[:3]), []), float)
    sizes = [len(got("派車隊", k, "q3")) for k in QS[:3]]
    sims = np.array([[r.choice(pool, n).mean() for n in sizes] for _ in range(20000)])
    print(f"[沒有任何改變時] q3 連續兩次往下的機會：{np.mean((sims[:, 0] > sims[:, 1]) & (sims[:, 1] > sims[:, 2])):.0%}")
    print("  看得出來的最小差距（九成把握的雜訊範圍）：" + "、".join(f"{n} 份 ±{np.percentile(abs(r.choice(pool, (20000, n)).mean(1) - r.choice(pool, (20000, n)).mean(1)), 90):.2f}" for n in (5, 7, 15, 30)))
    moves = []
    for t, q, (a, b) in product(TEAMS, [f"q{i}" for i in range(1, 9)], zip(QS, QS[1:])):
        moves.append((np.mean(got(t, b, q)) - np.mean(got(t, a, q)), t, q, b))
    big = [m for m in moves if abs(m[0]) >= .7]
    print(f"[五隊 × 八題 × 四次變動＝{len(moves)} 個數字] 變動 0.7 以上的有 {len(big)} 個；最大的三個：")
    for d, t, q, b in sorted(moves, key=lambda m: -abs(m[0]))[:3]:
        print(f"  {t} {q} {b}：{d:+.2f}")
    print("  對照：派車隊 q2 五季 " + " → ".join(f"{np.mean(got('派車隊', k, 'q2')):.2f}" for k in QS))
    x, y = got("司機隊", "2026Q3", "q3"), got("司機隊", "2026Q4", "q3")
    early = sum((got("司機隊", k, "q3") for k in QS[:3]), [])
    late = x + y
    print("[司機隊 q3 說壞消息不吃虧] " + " → ".join(f"{np.mean(got('司機隊', k, 'q3')):.2f}" for k in QS))
    print(f"  上一季比這一季：洗牌也有這麼大 {permute(x, y):.1%}；季目標前三季（{len(early)} 份）比後兩季（{len(late)} 份）：{np.mean(early):.2f} → {np.mean(late):.2f}，洗牌 {permute(early, late):.1%}")
