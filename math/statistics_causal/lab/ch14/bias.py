"""重做兩千次：用哪一種 X 會偏。"""
import numpy as np
from common import est, mine, sim, txt, world

N, R = 4_000, 2_000


def once(g):
    df, _ = world.checkout_ab(n=N, seed=int(g.integers(2 ** 31)))
    y, arm = df.spend.to_numpy(), df.arm.to_numpy()
    fail = (df.sessions - df.orders).to_numpy()
    fewer = df.sessions - np.where(arm == 1, g.binomial(fail, 0.2), 0)  # 自製瑕疵：新版比較順，失敗後少了兩成的重試
    raw, out = est.diff(y[arm == 0], y[arm == 1]), []
    for x in (df.spend_pre, df.sessions, fewer, df.orders):
        out += mine(y, x, arm)[:2]
    d = est.diff(fewer[arm == 0], fewer[arm == 1])
    return [raw.est, raw.se, *out, d.p < .05]


big = np.mean([world.checkout_ab(n=200_000, seed=s)[1]["spend_per_user"] for s in (900, 901)])
r = sim.repeat(once, R, seed=14)
rows = []
for j, name in enumerate(["不調整", "前期金額", "實驗期造訪（不受改版影響）", "實驗期造訪（改版讓人少重試）", "實驗期單數"]):
    e, s = r[:, 2 * j], r[:, 2 * j + 1]
    k = sim.score(e, big, e - 1.96 * s, e + 1.96 * s)
    rows.append([name, f"{k['mean']:+.1f}", f"{k['bias']:+.1f}", f"{k['mc_se']:.1f}", f"{k['sd']:.1f}", f"{100 * k['cover']:.1f}%"])
print(f"[每人金額] {N:,} 人、{R:,} 次，真值 {big:+.1f}")
print(txt.table(rows, ["拿什麼當 X", "平均估計", "偏誤", "模擬誤差", "晃動", "命中"]))
print(f"第四列的 X，兩組差異 p < 0.05 的次數：{100 * r[:, -1].mean():.0f}%")
