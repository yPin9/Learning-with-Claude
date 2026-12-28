"""偷看的代價：兩週的實驗每天看一次，p < 0.05 就喊停。"""
import numpy as np

rng = np.random.default_rng(19)
REPS, DAYS, PER_DAY = 20000, 14, 143  # 每組每天新增 143 人，14 天約 2,000 人


def z(effect):  # 每人只看一個結果：第一次嘗試有沒有訂到
    a = rng.binomial(PER_DAY, 0.62, (REPS, DAYS)).cumsum(1)
    b = rng.binomial(PER_DAY, 0.62 + effect, (REPS, DAYS)).cumsum(1)
    n = PER_DAY * np.arange(1, DAYS + 1)
    p = (a + b) / (2 * n)
    return (b - a) / n / np.sqrt(2 * p * (1 - p) / n), (b - a) / n


Z, _ = z(0)
print("[兩組完全一樣時，喊出「有差」的比例]")
for name, days in (("只在第 14 天看", [13]), ("第 7、14 天各看一次", [6, 13]), ("每天看", range(14))):
    print(f"  {name}：{(abs(Z[:, list(days)]) > 1.96).any(1).mean():.1%}")
c = np.quantile(abs(Z).max(1), 0.95)
print(f"  每天看，但門檻從 |z|>1.96 提高到 {c:.2f}：{(abs(Z) > c).any(1).mean():.1%}")

Z, D = z(0.03)
hit = (Z > 1.96)
first = np.where(hit.any(1), hit.argmax(1), -1)
won = first >= 0
print("[真實效果是 +3.0 個百分點時]")
print(f"  第 14 天才看：宣布勝利 {hit[:, -1].mean():.0%}，勝利時估計的效果平均 {100 * D[hit[:, -1], -1].mean():+.1f}")
early = won & (first < 7)
print(f"  每天看、一贏就停：宣布勝利 {won.mean():.0%}，估計的效果平均 {100 * D[won, first[won]].mean():+.1f}；第一週就停的那些 {100 * D[early, first[early]].mean():+.1f}")
