"""要幾個人點頭，等多久、會不會過。回覆時間借用 2026 下半年「變更送出到第一次有人看」的分布；各人互相獨立是假設。"""
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from ellab.data import between, hours, rows
from datetime import datetime as D

DAYS = np.array([hours(p["opened"], p["first_review"]) / 24 for p in between(rows("prs"), "opened", D(2026, 7, 1), D(2027, 1, 1)) if p["first_review"]])


def last(n, runs=20000, seed=31):
    """n 個人都回覆要幾天：各抽一個回覆時間，取最慢的那一個。"""
    return np.random.default_rng(seed).choice(DAYS, (runs, n)).max(axis=1)


if __name__ == "__main__":
    print(f"[一個人多久會回] {len(DAYS):,} 筆，中位數 {np.median(DAYS):.1f} 天，最慢的一成超過 {np.percentile(DAYS, 90):.1f} 天")
    print("要等幾個人   都回了（中位數）   最慢的一成    每人一成會反對，全部放行   每人兩成會反對")
    for n in (1, 2, 5, 8):
        x = last(n)
        print(f"  {n} 人          {np.median(x):4.1f} 天          {np.percentile(x, 90):4.1f} 天        {.9 ** n:4.0%}                    {.8 ** n:4.0%}")
    print("[改成訂期限：到期就由一個人決定] 五個必問的人")
    for d in (1, 2, 3, 5):
        heard = (DAYS <= d).mean()
        print(f"  {d} 天到期   每個人來得及回的機會 {heard:4.0%}   五個人都聽到了 {heard ** 5:4.0%}   至少漏掉一個 {1 - heard ** 5:4.0%}")
    print("[每個人都能擋下來：改完要再問一輪] 五個人，每改一次 4 天")
    r = np.random.default_rng(31)
    for p in (.1, .2, .3):
        total = []
        for _ in range(8000):
            t = 0.0
            while True:
                t += r.choice(DAYS, 5).max()
                if (r.random(5) >= p).all():
                    break
                t += 4
            total.append(t)
        print(f"  每人每輪 {p:.0%} 會反對   平均要 {1 / (1 - p) ** 5:.1f} 輪   中位數 {np.median(total):3.0f} 天   最慢的一成 {np.percentile(total, 90):3.0f} 天")
