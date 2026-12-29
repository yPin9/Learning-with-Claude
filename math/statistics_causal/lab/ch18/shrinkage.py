"""四十個營運區各自的效果：各看各的、全部合併、往中間收。"""
import numpy as np
from common import shrink, sim, txt

G, R = 40, 2_000
size = np.random.default_rng(1).lognormal(np.log(600), .7, G).astype(int)  # 每區每組人數，差很多


def once(g, spread):
    tau = g.normal(.10, spread, G)
    se = np.sqrt(2 / size)
    e = tau + g.normal(0, se)
    s, _, _ = shrink(e, se)
    mid = np.full(G, np.average(e, weights=1 / se ** 2))
    top = [np.argsort(-v)[:5] for v in (e, s)]
    return [*(np.mean((v - tau) ** 2) for v in (e, mid, s)), e[top[0]].mean() - tau[top[0]].mean(), s[top[1]].mean() - tau[top[1]].mean()]


rows = []
for spread in (0, .03, .06, .12):
    m = sim.repeat(lambda g: once(g, spread), R, seed=21).mean(0)
    rows.append([f"{spread:.2f}", *(f"{np.sqrt(v):.3f}" for v in m[:3]), f"{m[3]:+.3f}", f"{m[4]:+.3f}"])
print(f"[40 區，每區每組 {size.min()}～{size.max():,} 人，平均效果 0.10] {R:,} 次")
print(txt.table(rows, ["區間真正的差異", "各看各的", "全部合併", "收縮", "前五名高估", "收縮後高估"]))
