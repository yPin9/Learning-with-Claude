"""一份有偏誤的大問卷，值幾個隨機樣本。"""
import numpy as np

from common import population, sg, sim, txt

df = population()
y, w = df.spend.to_numpy(float), df.app_opens.to_numpy(float)
mu, sd, cdf = y.mean(), y.std(), np.cumsum(w) / w.sum()
off = (w * y).sum() / w.sum() - mu


def random_n(g, n):
    return [y[g.integers(0, len(y), n)].mean()]


def popup_n(g, n):  # 開 App 時隨機跳出問卷：開得越勤的人越容易被問到
    return [y[np.searchsorted(cdf, g.random(n))].mean()]


rows = []
for name, f, ns in (("隨機抽", random_n, (10, 100, 1_000)), ("App 彈窗", popup_n, (1_000, 10_000, 100_000))):
    for n in ns:
        s = sim.score(sim.repeat(lambda g: f(g, n), 400, seed=n)[:, 0], mu)
        rows.append([f"{name} {n:,} 人", sg(s['bias']), f"{s['sd']:.0f}", f"{s['rmse']:.0f}", f"{np.hypot(s['bias'], s['sd']):.0f}"])
print(f"[目標] 全體平均 {mu:.0f}；每列重複 400 次")
print(txt.table(rows, ["做法", "偏誤", "標準誤", "典型誤差", "√(偏誤²＋標準誤²)"]))
print(f"[換算] 彈窗的偏誤 {off:+.0f}；隨機抽 (σ÷偏誤)² = ({sd:.0f}÷{off:.0f})² = {(sd / off) ** 2:.1f} 人，典型誤差就一樣大")
