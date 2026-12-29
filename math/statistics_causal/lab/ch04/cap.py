"""封頂：晃動變小，估的東西也變了。"""
import numpy as np

from common import sim, skew, spend, txt

y = spend()
mu, R = y.mean(), 20_000
rows = []
for q in (1, 0.99, 0.95, 0.90):
    top = np.quantile(y, q)
    w = np.minimum(y, top)
    bias = w.mean() - mu
    sd = sim.draws(lambda g, s: w[g.integers(0, len(w), s)], lambda x: x.mean(axis=1), R, 400, seed=1).std()
    rmse = [np.sqrt(bias ** 2 + w.var() / n) for n in (400, 4_000, 20_000)]  # Ch 5：典型誤差² ＝ 偏誤² ＋ σ²/n
    rows.append(["不封頂" if q == 1 else f"P{100 * q:.0f}", f"{top:,.0f}", f"{w.mean():.0f}", f"{bias:.0f}", f"{skew(w):.1f}", f"{sd:.1f}"] + [f"{v:.1f}" for v in rmse])
print(f"目標是全體的平均 {mu:.0f}；晃動由 {R:,} 次抽樣量得")
print(txt.table(rows, ["封在", "上限", "封頂後平均", "偏掉", "偏態", "晃動（400 人）", "典型誤差 400 人", "4,000 人", "20,000 人"]))
top = np.quantile(y, 0.99)
print(f"[封頂不是刪除] 超過 {top:,.0f} 的人改記成 {top:,.0f}：平均 {np.minimum(y, top).mean():.0f}；把這些人整個刪掉：平均 {y[y <= top].mean():.0f}")
