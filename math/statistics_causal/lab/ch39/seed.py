"""換一個種子，自助區間的端點會晃多少？公式：2.67 ÷ √次數 個標準誤。"""
import numpy as np
from pipe import est, world
from stlab import txt

SE, SEEDS = 0.0327, 2_000  # 1.42 那份報告的標準誤
df, _ = world.checkout_ab()
x = df.spend.to_numpy(float)[:1_000]
pool = est.boot(x, reps=200_000, seed=391)[2]  # 二十萬個重抽結果；每個種子等於從這一大袋裡抽 B 個
unit, g = pool.std(), np.random.default_rng(392)
rows = []
for B in (200, 1_000, 10_000):
    ends = np.concatenate([np.quantile(pool[g.integers(0, len(pool), (50, B))], .025, axis=1) for _ in range(SEEDS // 50)])
    wob = ends.std() / unit
    base = 1.36 + g.random(SEEDS // 2) * 0.01  # 真正的端點落在哪裡是隨機的
    a, b = ((ends - ends.mean()) / unit * SE).reshape(2, -1)
    rows.append([f"{B:,}", f"{2.67 / np.sqrt(B):.3f}", f"{wob:.3f}", f"{wob * SE:.4f}", f"{100 * np.mean(np.round(base + a, 2) != np.round(base + b, 2)):.0f}%"])
print(f"[換種子] {SEEDS:,} 個種子；單位是標準誤")
print(txt.table(rows, ["重抽次數", "公式", "模擬", "換成 1.42 那份（單）", "兩個種子印到小數第二位不同"]))
