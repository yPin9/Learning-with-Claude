"""寫快三成、審查不變，全程快多少？一條排隊線的模擬，全部是假設。

每週五天、每天 8 小時；變更隨機到達，寫完排隊等審查，審查者共用一條隊伍，先到先審。
審查者接近全滿時，平均等待會隨模擬多久而變，那一行只看方向，不要引用數字。
"""
import heapq

import numpy as np


def run(per_day=3.2, write=6.0, review=1.0, reviewers=2, hours_each=2.0, days=2000, seed=29):
    """回傳（寫、等加審查、全程）的平均工作小時，與審查者的忙碌比例。

    reviewers 位審查者，每人每天能審 hours_each 小時，所以審一個實際要占用 review × 8 / hours_each 小時。
    """
    r = np.random.default_rng(seed)
    n = int(per_day * days)
    start = np.sort(r.uniform(0, days * 8, n))
    w = r.gamma(2, write / 2, n); ready = start + w
    work = r.gamma(2, review / 2, n) * 8 / hours_each
    free, out = [0.0] * reviewers, np.zeros(n)
    for i in np.argsort(ready):
        t = max(heapq.heappop(free), ready[i]) + work[i]
        heapq.heappush(free, t); out[i] = t
    k = slice(n // 10, n * 9 // 10)
    return w[k].mean(), (out - ready)[k].mean(), (out - start)[k].mean(), per_day * review / (reviewers * hours_each)


CASES = [("現在", {}), ("寫快三成，件數不變", dict(write=4.2)), ("寫快三成，件數多一成", dict(write=4.2, per_day=3.52)),
         ("寫快三成，件數多兩成", dict(write=4.2, per_day=3.84)), ("件數多兩成，審查一個少花兩成時間", dict(write=4.2, per_day=3.84, review=.8)),
         ("件數多兩成，多一位審查者", dict(write=4.2, per_day=3.84, reviewers=3))]

if __name__ == "__main__":
    print("[模擬] 寫｜等審查加審查｜全程（工作小時）｜審查者有多滿")
    base = None
    for name, kw in CASES:
        x = np.mean([run(seed=s, **kw) for s in range(29, 41)], axis=0)
        base = base or x[2]
        print(f"  {name}：{x[0]:.1f}｜{x[1]:.1f}｜{x[2]:.1f}（{x[2] / base - 1:+.0%}）｜{x[3]:.0%}")
