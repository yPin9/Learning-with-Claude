"""警報沒響的時候，結果可能已經歪了多少。"""
import numpy as np
from common import est, heads, lift, sim, txt, world

R, CASES = 100, [(0, 0), (0, .01), (0, .02), (0, .03), (0, .05), (.03, .03)]


def once(g):
    df, _ = world.checkout_ab(n=40_000, seed=int(g.integers(2 ** 31)))
    arm, zero, out = df.arm.to_numpy(), (df.orders == 0).to_numpy(), []
    for lost_old, lost_new in CASES:  # 新版少掉的是「一次都沒結成」的人；舊版少掉的是隨便哪個人
        gone = (arm == 1) & zero & (g.random(len(df)) < lost_new * np.sum(arm == 1) / np.sum((arm == 1) & zero))
        gone |= (arm == 0) & (g.random(len(df)) < lost_old)
        d = df[~gone]
        out += [est.srm(heads(d.arm)) < .001, lift(d)]
    return out


r = sim.repeat(once, R, seed=19).mean(0)
print(f"[新版悄悄少掉幾個人] 每組約兩萬人，重做 {R} 次，門檻 p < 0.001")
print(txt.table([[f"舊版少 {100 * a:.0f}%、新版少 {100 * b:.0f}%", f"{100 * r[2 * i]:.0f}%", f"{r[2 * i + 1]:+.2f}", f"{r[2 * i + 1] - r[1]:+.2f}"] for i, (a, b) in enumerate(CASES)],
                ["情況", "SRM 響", "量到的效果", "被抬高"]))
