"""重抽人，還是重抽結帳紀錄。"""
import numpy as np

from common import control, est, sim, txt

c = control()
s, k = c.sessions.to_numpy(), c.orders.to_numpy()
rate, n = k.sum() / s.sum(), 2_000
g = sim.rng(41)
real = np.array([k[i].sum() / s[i].sum() for i in (g.integers(0, len(s), n) for _ in range(5_000))])
i = g.integers(0, len(s), n)
si, ki = s[i], k[i]
people = est.boot_ratio(ki, si, reps=5_000, seed=1)
N, K = int(si.sum()), int(ki.sum())
rowsb = g.binomial(N, K / N, 5_000) / N  # 每一次結帳是一列 0／1；重抽 N 列的成功數就是二項分布
print(f"[結帳成功率] 母體 {100 * rate:.1f}%；抽 {n:,} 人，共 {N:,} 次結帳")
print(txt.table([["真的重抽母體", f"{100 * real.std():.2f}", ""], ["以人為單位重抽", f"{100 * people.std():.2f}", f"{people.std() / real.std():.2f}"],
                 ["以每次結帳為單位重抽", f"{100 * rowsb.std():.2f}", f"{rowsb.std() / real.std():.2f}"]], ["", "標準誤（百分點）", "是真正晃動的幾倍"]))
