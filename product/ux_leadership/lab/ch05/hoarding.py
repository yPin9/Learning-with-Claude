"""「先佔著比較安心」讓供給看起來不足。全部參數都是作者的假設，用來看方向，不能估計真實比例。"""
import numpy as np

ROOMS, HOURS, MEETINGS, PROXY = 3, 12, 20, 0.4   # 3 間房 × 12 個整點；每天 20 場真的會議，四成由代訂者處理
PEAK = np.array([1, 2, 4, 4, 2, 1, 4, 4, 3, 2, 1, 1]) / 29   # 08–20 點的需求權重：上午與下午各有一個高峰
rng = np.random.default_rng(5)


def day(holds):
    held = np.minimum(np.bincount(rng.choice(HOURS, holds, p=PEAK), minlength=HOURS), ROOMS)   # 前一天先佔的
    total, used, fail = held.copy(), 0, 0
    for h in rng.choice(HOURS, MEETINGS, p=PEAK):
        if rng.random() < PROXY and held[h]:       # 代訂者的會議：拿出先佔的那一間
            held[h] -= 1
            used += 1
        elif total[h] < ROOMS:                     # 其他人：看系統上還有沒有空房
            total[h] += 1
            used += 1
        else:
            fail += 1
    return fail / MEETINGS, total.sum() / (ROOMS * HOURS), used / (ROOMS * HOURS)


print("每天先佔  訂不到  系統顯示被訂走  真的有人用")
for holds in (0, 5, 10, 15):
    f, shown, real = np.mean([day(holds) for _ in range(4000)], axis=0)
    print(f"{holds:>5} 筆  {f:>5.0%}  {shown:>12.0%}  {real:>10.0%}")
