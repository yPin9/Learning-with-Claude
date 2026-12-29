"""利用率與等待：五個人能互相支援，和五個人各守一塊。模型是 ellab/sim.py 的 team_queue。

為了只看利用率，這裡沒有插單、沒有切換成本，而且每人一次只做一件（wip_limit=1），
所以 lead 扣掉 cycle 就是排在門外的時間。
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from ellab.sim import team_queue


def wait(people, per_week, weeks=4000, seed=23):
    x = team_queue(people=people, arrivals_per_week=per_week, work_days=3.5, wip_limit=1, weeks=weeks, seed=seed)
    return x["utilization"], x["lead"] - x["cycle"]


if __name__ == "__main__":
    print("每週進來  利用率｜互相支援：開工前等幾天｜各守一塊：開工前等幾天")
    for a in (3.1, 4.1, 5.0, 5.6, 5.9):
        u, pooled = wait(5, a)
        _, solo = wait(1, a / 5, weeks=20000)
        print(f"  {a:.1f} 件    {u:4.0%}  ｜{pooled:5.1f} {'█' * round(pooled):<14}｜{solo:5.1f} {'█' * min(60, round(solo))}")
