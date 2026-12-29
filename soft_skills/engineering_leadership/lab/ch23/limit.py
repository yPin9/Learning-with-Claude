"""在製品上限有沒有用？看切換成本。每格重複 40 次、每次一年。"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from ellab.sim import team_queue

BASE = dict(people=5, arrivals_per_week=4.0, work_days=4.0, interrupts_per_week=2.2, interrupt_days=1.5, weeks=52)


def row(limit, cost, n=40):
    r = [team_queue(**BASE, wip_limit=limit, switch_cost=cost, seed=s) for s in range(n)]
    m = lambda k: sum(x[k] for x in r) / n
    return m("cycle"), m("lead"), m("done"), m("avg_wip")


if __name__ == "__main__":
    for cost in (0, .05, .10):
        print(f"[手上每多一件，當天損失 {cost:.0%}]  開始到完成｜到達到完成｜一年做完幾件")
        for lim in (None, 3, 2, 1):
            c, l, d, w = row(lim, cost)
            print(f"  {'不設上限' if lim is None else f'每人 {lim} 件':<7}  {c:5.1f} 天  ｜{l:5.1f} 天  ｜{d:4.0f}")
