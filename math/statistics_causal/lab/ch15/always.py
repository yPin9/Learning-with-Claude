"""信賴序列：賭局的直覺、撐多久都有效、以及它寬多少。"""
import numpy as np
from common import est, paths, sim, txt


def wealth(e, se, tau):
    """賭「真值來自 N(0, tau²)」：本金 1 元，到目前為止變成幾元。沒有效果時這是公平賭局。"""
    v = se ** 2
    return np.sqrt(v / (v + tau ** 2)) * np.exp(tau ** 2 * e ** 2 / (2 * v * (v + tau ** 2)))


g, rows = np.random.default_rng(154), []
span = np.logspace(0, 4, 161)  # 從第一次看到現在，資料變成幾倍；每十倍看 40 次
e, se = paths(g, 40_000, span, se=1.0)  # 資料量 1 時的標準誤是 1
z, w = np.abs(e / se) > 1.96, wealth(e, se, 0.3)
lo, hi = est.always_valid(e, se, 0.3)
assert (((lo > 0) | (hi < 0)) == (w >= 20)).all()  # 區間不含 0 ⇔ 財富到過 20
print("[沒有效果，一直看下去] 四萬個實驗")
for k in (1, 10, 100, 1000, 10000):
    m = span <= k * 1.0001
    rows.append([f"{k:,}", f"{100 * sim.rate(z[:, m].any(1))[0]:.1f}%", f"{100 * sim.rate((w[:, m] >= 20).any(1))[0]:.1f}%"])
print(txt.table(rows, ["資料變成幾倍", "用 1.96 喊過有差", "賭客到過 20 元"]))
print(f"  賭客的平均財富：資料 1 倍時 {w[:, 0].mean():.2f}、10 倍時 {w[:, 40].mean():.2f}")
best = np.max([wealth(e, se, t) for t in np.logspace(-3, 1, 25)], axis=0)  # 每次都挑最有利的 τ
print(f"  如果每次看都改用當下最有利的 τ：{100 * (best >= 20).any(1).mean():.1f}%")

print("[代價] 區間半寬是「只看一次」的幾倍；τ 是事先猜的效果（百分點）")
ses = [1.5, 0.83, 0.53, 0.373, 0.19, 0.08]
print(txt.table([[f"τ＝{t}"] + [f"{(est.always_valid(0, s, t)[1] / (1.96 * s)):.2f}" for s in ses] for t in (0.3, 0.8, 1.5, 5.0)],
                ["標準誤", *[f"{s:g}" for s in ses]]))
