"""小樣本的平均由誰決定。"""
import numpy as np

from common import sim, spend, txt

y = spend()
g = sim.rng(8)
bell = lambda s: g.normal(y.mean(), 80, s)  # noqa: E731  每人差不多：同樣的平均，標準差 80
rows = []
for name, draw in (("每人差不多", bell), ("真實的消費", lambda s: y[g.integers(0, len(y), s)])):
    for n in (20, 200):
        x = draw((40_000, n))
        m, top = x.mean(axis=1), x.max(axis=1)
        lo, hi = np.quantile(m, [0.05, 0.95])
        rows.append([name, f"{n}", f"{lo:.0f}～{hi:.0f}", f"{100 * np.mean(top / x.sum(axis=1)):.0f}%", f"變 {100 * np.mean((x.sum(axis=1) - top) / (n - 1) / m - 1):.1f}%"])
print(txt.table(rows, ["資料", "幾人", "九成的平均落在", "最大一人占總額", "拿掉那個人，平均"]))
x = y[g.integers(0, len(y), (20_000, 30, 20))]  # 三十家一模一樣的店，各看二十位客人
m = x.mean(axis=2)
best = m.argmax(axis=1)
r = np.arange(len(m))
med = np.median(x, axis=2)
print("[三十家一模一樣的店，各抽 20 位客人，選平均最高的]")
print(f"  冠軍的平均 {m[r, best].mean():.0f} 元，墊底的 {m.min(axis=1).mean():.0f} 元；真值都是 {y.mean():.0f}")
print(f"  冠軍店裡最大的那位客人，占全店 {100 * (x[r, best].max(axis=1) / x[r, best].sum(axis=1)).mean():.0f}%")
print(f"  冠軍店的中位數平均 {med[r, best].mean():.0f} 元（所有店 {med.mean():.0f}）")
