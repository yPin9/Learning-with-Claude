"""Step 1：同一欄資料、六種做法。只用上一季的紀錄，不碰檢查器的城市。"""
import numpy as np

from factory import history, txt

y = history()
buy = y > 0
P95 = np.quantile(y, 0.95)
ways = {
    "平均": lambda x: x.mean(),
    f"封頂在 P95（{P95:,.0f}）": lambda x: np.minimum(x, P95).mean(),
    "中位數": lambda x: np.median(x),
    "中間一半的平均": lambda x: np.sort(x)[len(x) // 4:len(x) - len(x) // 4].mean(),
    "log(x＋1) 平均再還原": lambda x: np.exp(np.log(x + 1).mean()) - 1,
    "只看有下單的，log 平均再還原": lambda x: np.exp(np.log(x[x > 0]).mean()),
}
g = np.random.default_rng(1)
pick = g.integers(0, len(y), (4_000, 400))
rows = []
for k, f in ways.items():
    v = np.array([f(y[i]) for i in pick])
    rows.append([k, f"{f(y):.0f}", f"{100 * (y < f(y)).mean():.0f}%", f"{v.std():.0f}", f"{np.sqrt(np.mean((v - y.mean()) ** 2)):.0f}", f"{f(y * 10) / 10:.0f}"])
print(f"[上一季] {len(y):,} 人；沒下單的 {100 * (~buy).mean():.0f}%；每次抽 400 人")
print(txt.table(rows, ["做法", "整座城市", "低於它的人", "抽樣的晃動", "拿來猜平均的典型誤差", "改用角記帳再換回元"]))
half = np.where(buy & (g.random(len(y)) < 0.17), 0, y)
print(f"[換一座城] 價格一樣，沒下單的人變成 {100 * (half == 0).mean():.0f}%：平均 {half.mean():.0f}、最後一種做法 {ways['只看有下單的，log 平均再還原'](half):.0f}")
