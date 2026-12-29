"""等到第幾週才看得出方向：旁路為負時，用最近四週的速度外推。"""
import numpy as np
from common import est, sim, txt, world

ends = (4, 8, 12, 16, 26)


def one(g, leak):
    df, _ = world.coupon_longterm(n=40_000, leak=leak, seed=int(g.integers(1 << 40)))
    y, arm = df[[f"w{k}" for k in range(1, 27)]].to_numpy(float), df.arm.to_numpy()
    d = y[arm == 1].mean(0) - y[arm == 0].mean(0)
    guess = [d[:k].sum() + (26 - k) * d[max(0, k - 4):k].mean() for k in ends]
    recent = [y[:, k - 4:k].sum(1) for k in ends]
    z = [est.diff(r[arm == 0], r[arm == 1]) for r in recent]
    return guess + [v.hi < 0 for v in z]


for leak in (0.0, -0.03):
    r = sim.repeat(lambda g: one(g, leak), 60, seed=192)
    t = world.coupon_longterm(n=100, leak=leak)[1]
    total = t["early"] + t["late"]
    print(f"[旁路 {leak:+.2f}] 半年真值 {total:+.2f} 單，60 次")
    print(txt.table([["外推半年"] + [f"{v:+.2f}" for v in r[:, :5].mean(0)], ["晃動"] + [f"{v:.2f}" for v in r[:, :5].std(0, ddof=1)],
                     ["看出最近四週為負"] + [f"{100 * v:.0f}%" for v in r[:, 5:].mean(0)]], ["看到第幾週", *map(str, ends)]))
