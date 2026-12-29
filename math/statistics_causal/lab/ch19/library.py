"""拿過去的實驗校準：每個實驗是一個點（習慣多幾天，之後多幾單）。強的實驗、弱的實驗、切半修正。"""
import numpy as np
from common import STRUCT, jump, quick, slope, txt

g = np.random.default_rng(190)
e = []
for boost in np.linspace(0, 1, 20):
    arm, h, y, _ = quick(g, 40_000, boost)
    e.append([jump(h, arm), jump(y, arm)])
e = np.array(e)
s, b = slope(e[:, 1], e[:, 0])
print("[20 個強弱不同的舊實驗] 橫軸：習慣多幾天；縱軸：第 5～26 週多幾單")
print(txt.scatter(e[:, 0], e[:, 1], rows=9, cols=44))
print(f"  斜率 {s:.2f}（工廠的真值 {STRUCT:.2f}），截距 {b[0]:+.2f}")
r = e[:, 1] - b[0] - s * e[:, 0]
se0 = np.sqrt(r @ r / 18 * (1 / 20 + e[:, 0].mean() ** 2 / ((e[:, 0] - e[:, 0].mean()) ** 2).sum()))
print(f"  截距的 95% 區間 {b[0] - 2.101 * se0:+.2f}～{b[0] + 2.101 * se0:+.2f}")
print(f"  用在八折券：{b[0]:+.2f} ＋ {s:.2f} × 0.54 ＝ {b[0] + s * 0.54:+.2f}（真值 +0.46）")

# 下面要做幾十萬個實驗，所以不再逐人模擬：每個實驗的兩個估計值 ＝ 真值 ＋ 一次二維常態的手氣，
# 手氣的共變異由沒拿券的人量出來（同一個人的習慣天數和之後的單數高度相關，手氣就會一起動）。
arm, h, y, _ = quick(g, 200_000, 0.0)
V = np.cov(h, y)
R, rows = 2000, []


def batch(k, n, top):
    """R 批、每批 k 個實驗、每個 n 人。回傳 (R, k, 前後兩半, [習慣, 之後])。"""
    true = g.uniform(0, top, (R, k, 1))
    real = np.concatenate([true, 0.10 + STRUCT * true], 2)[:, :, None]
    return real + g.multivariate_normal([0, 0], V * 8 / n, (R, k, 2))  # 半個實驗每組 n/4 人


def cov(a, b):
    return ((a - a.mean(1, keepdims=True)) * (b - b.mean(1, keepdims=True))).sum(1)


for name, k, n, top in (("強：習慣多 0～1.5 天", 40, 20_000, 1.5), ("弱：習慣多 0～0.2 天", 40, 20_000, .2), ("弱：習慣多 0～0.2 天", 400, 20_000, .2)):
    x = batch(k, n, top)
    m = x.mean(2)
    direct = cov(m[:, :, 0], m[:, :, 1]) / cov(m[:, :, 0], m[:, :, 0])
    split = (cov(x[:, :, 0, 0], x[:, :, 1, 1]) + cov(x[:, :, 1, 0], x[:, :, 0, 1])) / (2 * cov(x[:, :, 0, 0], x[:, :, 1, 0]))
    q = np.quantile(split, [.05, .95])
    rows.append([name, f"{k}", f"{np.median(direct):.2f}", f"{np.median(split):.2f}", f"{q[0]:.2f}～{q[1]:.2f}"])
print(f"[從一批舊實驗算出的斜率] 每個實驗 2 萬人，各做 {R:,} 批，中位數；真值 {STRUCT:.2f}")
print(txt.table(rows, ["舊實驗的種類", "幾個", "直接迴歸", "切半修正", "切半：九成落在"]))
