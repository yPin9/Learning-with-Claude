"""兩種成功率：每次結帳一票，還是每個人一票。"""
import numpy as np

from common import est, sim, txt, world

s, k = np.array([1, 1, 2, 2, 14]), np.array([1, 0, 1, 2, 7])
print("[五個人] 結帳次數 " + "、".join(map(str, s)) + "；成功次數 " + "、".join(map(str, k)))
print(f"  每次結帳一票：{k.sum()} ÷ {s.sum()} ＝ {100 * k.sum() / s.sum():.0f}%")
print(f"  每個人一票：（{'＋'.join(f'{100 * a / b:.0f}' for a, b in zip(k, s))}）÷ 5 ＝ {100 * (k / s).mean():.0f}%")
df, truth = world.checkout_ab()
a, b = (df[df.arm == i] for i in (0, 1))
p0, p1, n = truth.hidden.p0, truth.hidden.p1, df.sessions
f = lambda e: f"{100 * e.est:+.2f}（{100 * e.lo:.2f}～{100 * e.hi:.2f}）"  # noqa: E731
print("[一頁結帳] 百分點")
print(txt.table([["每次結帳一票", f"{100 * a.orders.sum() / a.sessions.sum():.1f}%", f(est.diff_ratio(a.orders, a.sessions, b.orders, b.sessions)), f"{100 * (n * (p1 - p0)).sum() / n.sum():+.2f}"],
                 ["每個人一票", f"{100 * (a.orders / a.sessions).mean():.1f}%", f(est.diff(a.orders / a.sessions, b.orders / b.sessions)), f"{100 * (p1 - p0).mean():+.2f}"]], ["", "舊版", "新版 − 舊版", "真值"]))
g, N = sim.rng(1), 40_000
heavy, arm = g.random(N) < 0.15, g.integers(0, 2, N)
s = 1 + g.poisson(np.where(heavy, 9, 0.6))
p = 0.60 + 0.15 * heavy + arm * np.where(heavy, -0.03, 0.03)
k = g.binomial(s, p)
print("[另造一個改動] 八成五的人偶爾來（+3 個百分點），一成五是常客、每兩週約 10 次（−3 個百分點）")
i, j = arm == 0, arm == 1
print(txt.table([["每次結帳一票", f(est.diff_ratio(k[i], s[i], k[j], s[j]))], ["每個人一票", f(est.diff(k[i] / s[i], k[j] / s[j]))]], ["", "新版 − 舊版（百分點）"]))
print(f"  常客占人數 {100 * heavy.mean():.0f}%，占結帳次數 {100 * s[heavy].sum() / s.sum():.0f}%")
