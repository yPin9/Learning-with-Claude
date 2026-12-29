"""delta method：拆成每人一個數字。接 Ch 8 的同一份 2,000 人樣本。加 --wrong 會忘記分母也在晃。"""
import sys

import numpy as np

from common import est, mine, rows_se, sim, txt, world

WRONG = "--wrong" in sys.argv
df, _ = world.checkout_ab()
c = df[df.arm == 0]
s, k = c.sessions.to_numpy(), c.orders.to_numpy()
r, n, g = k.sum() / s.sum(), 2_000, sim.rng(41)       # 和 ch08/unit.py 同一個種子
idx = [g.integers(0, len(s), n) for _ in range(5_000)]
S, K = np.array([s[i].mean() for i in idx]), np.array([k[i].mean() for i in idx])
i = g.integers(0, len(s), n)
si, ki = s[i], k[i]
print("[前五個人] 比照平均成功率，多成功了幾次")
rh = ki.sum() / si.sum()
print(txt.table([[f"{a}", f"{b}", f"{b} − {rh:.3f}×{a} ＝ {b - rh * a:+.2f}"] for a, b in zip(si[:5], ki[:5])], ["結帳", "成功", "e"]))
exact, approx = (K - r * S) / S, (K - r * S) / s.mean()
print(f"[近似有多準] 5,000 份 2,000 人的樣本：恆等式的誤差最大 {np.abs(K / S - r - exact).max():.0e}；分母換成固定值之後，最多差 {100 * np.abs(exact - approx).max():.3f} 個百分點")
one = (ki.std(ddof=1) / np.sqrt(n) / si.mean()) if WRONG else mine(ki, si)[1]
v = {"真的重抽母體": (K / S).std(), "以人重抽（自助法）": est.boot_ratio(ki, si, reps=5_000, seed=1).std(), "delta method，四行版": one, "est.ratio": est.ratio(ki, si)[1], "每次結帳當獨立": rows_se(ki, si)[1]}
print(f"[結帳成功率的標準誤] {n:,} 人，百分點")
print(txt.table([[a, f"{100 * b:.3f}", f"{b / v['真的重抽母體']:.2f}"] for a, b in v.items()], ["", "標準誤", "是真正晃動的幾倍"]))
bad = abs(one / v["est.ratio"] - 1) > 1e-9
print("  四行版和 est.ratio " + ("不符" if bad else "一致"))
sys.exit(int(bad))
