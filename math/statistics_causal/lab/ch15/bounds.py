"""群組序貫：門檻從哪裡來、花掉多少額度、付出多少樣本。"""
import numpy as np
from common import est, paths, sim, txt
from scipy import optimize, stats

g, k = np.random.default_rng(151), 5
t = np.arange(1, k + 1) / k
e, se = paths(g, 200_000, t, se=1)
z0 = e / se
kinds = [("每次 1.96", np.full(k, 1.96)), ("Pocock", est.gs_bounds(t, shape="pocock")), ("O'Brien–Fleming", est.gs_bounds(t))]
print("[門檻] 平均看五次，全部的誤報控制在 5%")
print(txt.table([[n] + [f"{v:.2f}" for v in c] for n, c in kinds], ["", *[f"第 {j} 次" for j in range(1, 6)]]))
print("[額度花在哪裡] 到第幾次為止，累積誤報（二十萬次）")
print(txt.table([[n] + [f"{100 * sim.rate((np.abs(z0[:, :j]) > c[:j]).any(1))[0]:.2f}%" for j in range(1, 6)] for n, c in kinds],
                ["", *[f"第 {j} 次" for j in range(1, 6)]]))


def cost(t, c, power):
    """要達到同樣檢定力，最多要幾倍的人；以及有效果、沒效果時平均用掉幾倍的人。"""
    b = np.sqrt(t) * paths(np.random.default_rng(152), 200_000, t, se=1)[0] * np.sqrt(t)  # 累積總和
    z = lambda drift: np.abs((b + drift * t) / np.sqrt(t)) > c  # noqa: E731
    drift = optimize.brentq(lambda v: z(v).any(1).mean() - power, 1, 6, xtol=1e-3)
    big = (drift / (stats.norm.ppf(.975) + stats.norm.ppf(power))) ** 2
    used = lambda hit: np.where(hit.any(1), t[hit.argmax(1)], 1).mean() * big  # noqa: E731
    return big, used(z(drift)), used(z(0))


print("[代價] 檢定力固定 80%，和「只看一次」相比要幾倍的人")
print(txt.table([[n, *[f"{v:.2f}" for v in cost(t, c, .8)]] for n, c in kinds[1:]], ["", "最多", "真的有效時平均", "沒有效時平均"]))
two = np.array([.5, 1])
print(f"  對照 FDA 指引的例子：半途看一次、檢定力 90%、有效時平均用 {cost(two, est.gs_bounds(two), .9)[1]:.2f} 倍")
