"""A/A 測試模擬：兩組用同一張表單，檢定應該只有 5% 的時候說「有差」。比較兩種分析單位。"""
import numpy as np
from scipy import stats

rng = np.random.default_rng(19)
N, REPS = 1000, 4000  # 每組人數、重複幾次實驗


def arm(heavy):
    n = 1 + rng.poisson(1.6, (REPS, N))
    if heavy:  # 每 20 人有 1 位像怡君的代訂者，兩週訂 20 到 40 次
        vip = rng.random((REPS, N)) < 0.05
        n = np.where(vip, rng.integers(20, 41, (REPS, N)), n)
    p = np.clip(rng.normal(0.62, 0.16, (REPS, N)), 0.02, 0.99)  # 每個人自己的成功機率不同
    return n, rng.binomial(n, p)


def test(a, b):
    out = []
    for unit in ("嘗試", "使用者"):
        r, var = [], 0
        for n, s in (a, b):
            T = n.sum(1); q = s.sum(1) / T; r.append(q)
            var = var + (q * (1 - q) / T if unit == "嘗試" else ((s - q[:, None] * n) ** 2).sum(1) / (N - 1) * N / T ** 2)
        out.append((2 * stats.norm.sf(abs((r[1] - r[0]) / var ** 0.5)) < 0.05).mean())
    return out


for name, heavy in (("每人約 1 到 5 次", False), ("其中 5% 是重度代訂者", True)):
    x, y = test(arm(heavy), arm(heavy))
    print(f"  {name}：把每次嘗試當獨立 → 誤報 {x:.1%}；以使用者為單位 → 誤報 {y:.1%}")
