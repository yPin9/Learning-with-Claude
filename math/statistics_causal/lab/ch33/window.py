"""精選徽章其實沒有用。窗子越大越穩，也越會把 S 形看成落差。再看高次曲線。"""
import numpy as np
from common import badge, poly, sim, txt

R, HS = 600, (2, 4, 6, 8, 12, 24)
res = {(d, h): [] for d in (1, 2) for h in HS}
high = {k: [] for k in range(1, 7)}
for g in map(np.random.default_rng, np.random.SeedSequence(33).spawn(R)):
    x, y = badge(g)
    for k in res:
        res[k].append(poly(y, x, k[1], k[0]))
    for k in high:
        high[k].append(poly(y, x, 200, k))  # 窗子大到全部的店都進來，權重也幾乎一樣


def row(name, v):
    b, se = np.array(v).T
    q = sim.score(b, 0)
    return [name, f"{q['bias']:+.2f}", f"{q['sd']:.2f}", f"{q['rmse']:.2f}", f"{100 * np.mean(np.abs(b) > 1.96 * se):.0f}%"]


head = ["平均量到", "晃動", "典型誤差", "說「顯著」"]
print(f"[精選徽章，真正的效果是 0] 4,200 家店，{R} 次")
print(txt.table([row(f"±{h} 分，直線", res[1, h]) for h in HS] + [row(f"±{h} 分，二次", res[2, h]) for h in HS], ["做法", *head]))
print("[所有的店都用，曲線次數越來越高]")
print(txt.table([row(f"{k} 次", high[k]) for k in high], ["做法", *head]))
one = [f"{high[k][0][0]:+.1f}" for k in high]
print(f"  同一份資料（第 1 次），一到六次依序說：{'、'.join(one)}")
