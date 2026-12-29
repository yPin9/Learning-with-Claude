"""變異從哪裡來：同一個人每次的手氣，和人跟人的不同。什麼時候當成獨立也沒關係。"""
import numpy as np

from common import sim, txt, world

df, truth = world.checkout_ab()
S, P = df.sessions.to_numpy(), truth.hidden.p0.to_numpy()
g = sim.rng(2)


def row(name, s, p):
    r = (s * p).sum() / s.sum()
    luck, people, once = (s * p * (1 - p)).mean(), ((s * (p - r)) ** 2).mean(), (s * (p - r) ** 2).mean()
    k = g.binomial(s, p)
    e = k - k.sum() / s.sum() * s
    return [name, f"{luck:.3f}", f"{people:.3f}", f"{luck + people:.3f}", f"{e.var():.3f}", f"{luck + once:.3f}", f"{np.sqrt((luck + once) / (luck + people)):.2f}"]


heavy = g.random(len(S)) < 0.05
print("每人 e 的變異")
print(txt.table([row("一頁結帳", S, P), row("每個人本事相同", S, np.full(len(S), 0.583)), row("每個人只結帳一次", np.ones_like(S), P), row("5% 的人次數 ×12", np.where(heavy, 12 * S, S), P)],
                ["", "手氣", "人不同", "兩者相加", "模擬", "當成獨立", "標準誤只有幾倍"]))
