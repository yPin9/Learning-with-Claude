"""少一個人之後的半年：五種做法。模型是 ellab/sim.py 的 team_queue，重複 200 次取平均。

需求量抄自 gap.py（每週計畫工作 4.8 件、每件 4.9 人日；插單 2.2 件、每件 1.5 人日）。
一個估計人日當作一個人一天的產能，這是假設。切換成本 5% 與 10% 也是假設。
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from ellab.sim import team_queue

BASE = dict(people=5, arrivals_per_week=4.8, work_days=4.9, interrupts_per_week=2.2, interrupt_days=1.5, weeks=26)
OPTIONS = [("維持 6 人（對照）", dict(people=6)), ("走一人，什麼都不改", {}), ("插單砍半", dict(interrupts_per_week=1.1)), ("每人最多兩件", dict(wip_limit=2)),
           ("計畫工作少接兩成", dict(arrivals_per_week=4.8 * .8)), ("後面三項一起", dict(interrupts_per_week=1.1, wip_limit=2, arrivals_per_week=4.8 * .8))]


def run(kw, cost, n=200):
    """半年做完幾件計畫工作（team_queue 會丟掉前兩成當暖機，這裡用 done 欄，算的是全部）。"""
    return sum(team_queue(**{**BASE, **kw}, switch_cost=cost, seed=s)["done"] for s in range(n)) / n


if __name__ == "__main__":
    print("半年內做完的計畫工作件數｜手上每多一件，當天損失 5%｜損失 10%")
    for name, kw in OPTIONS:
        came = {**BASE, **kw}["arrivals_per_week"] * 26
        a, b = run(kw, .05), run(kw, .10)
        print(f"  {name:<10} 進來 {came:3.0f}｜做完 {a:3.0f}、剩 {came - a:3.0f}｜做完 {b:3.0f}、剩 {came - b:3.0f}")
