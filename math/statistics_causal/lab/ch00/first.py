"""兩組完全一樣，量出來會差多少？"""
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from stlab import sim, txt  # noqa: E402

N, P, REPS = 200, 0.60, 20_000  # 每組 200 人，真正的結帳成功率都是 60%
g = sim.rng(0)
people = g.binomial(N, P, REPS) - g.binomial(N, P, REPS)  # B 比 A 多幾個人成功（用整數比大小，不受浮點誤差影響）
gap = 100 * people / N

print(f"[前五次] " + "、".join(f"{v:+.1f}" for v in gap[:5]) + " 個百分點")
print(f"[{REPS:,} 次的分布] B − A，單位是百分點")
print(txt.hist(gap, bins=13, lo=-16.25, hi=16.25, fmt="{:>+7.2f}", mark={"真正的差距": 0}))
for cut in (3, 5, 10):
    p, se = sim.rate(np.abs(people) >= cut * N // 100)
    print(f"差 {cut:>2} 個百分點以上：{100 * p:.1f}%（模擬誤差 ±{100 * 1.96 * se:.1f}）")
