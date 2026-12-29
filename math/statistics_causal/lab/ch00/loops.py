"""同一個模擬，兩種寫法；以及三種把亂數用錯的方式。"""
import sys
import time
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from stlab import sim  # noqa: E402

N, REPS = 200, 20_000


def slow():
    g, out = sim.rng(1), []
    for _ in range(REPS):
        out.append(g.normal(0, 1, N).mean())
    return np.array(out)


def fast():
    return sim.draws(lambda g, shape: g.normal(0, 1, shape), lambda x: x.mean(axis=1), REPS, N, seed=1)


t = []
for f in (slow, fast):
    s = time.perf_counter()
    x = f()
    t.append(time.perf_counter() - s)
    print(f"{f.__name__}：平均的標準差 {x.std():.4f}（理論 1/√200 = {1 / np.sqrt(N):.4f}）")
print(f"slow {t[0]:.2f} 秒、fast {t[1]:.2f} 秒", file=sys.stderr)

print("[錯 1] 迴圈裡每次都重設同一個種子")
x = np.array([np.random.default_rng(1).normal(0, 1, N).mean() for _ in range(100)])
print(f"  100 次的標準差 {x.std():.4f}：其實只抽了一次")
print("[錯 2] 處理組和對照組用同一個種子")
a, b = np.random.default_rng(5).normal(0, 1, N), np.random.default_rng(5).normal(0, 1, N)
print(f"  兩組的相關 {np.corrcoef(a, b)[0, 1]:.2f}，差距永遠是 {abs(a.mean() - b.mean()):.1f}")
print("[錯 3] 模擬次數太少：真正的誤報率是 5%，只跑 100 次會看到")
z = sim.rng(2).normal(size=(8, 100))
print("  " + "、".join(f"{100 * r:.0f}%" for r in (np.abs(z) > 1.96).mean(axis=1)))
for reps in (100, 1_000, 10_000, 100_000):
    print(f"  跑 {reps:>7,} 次，95% 的時候落在 5% ± {100 * 1.96 * np.sqrt(0.05 * 0.95 / reps):.1f}")
