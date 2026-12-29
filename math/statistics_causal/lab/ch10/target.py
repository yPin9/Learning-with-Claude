"""把虛無假設從 0 換成打平點：要看清楚的是「真值離打平點多遠」。"""
import numpy as np

from common import Z, est, sim, txt, world

M = 0.9  # 整合費的打平點（百分點，Ch 7）
df, truth = world.checkout_ab()
a, b = (df[df.arm == i] for i in (0, 1))
e = est.diff_ratio(a.orders, a.sessions, b.orders, b.sessions)
d, se = 100 * e.est, 100 * e.se
print(f"[一頁結帳] {d:+.2f} 個百分點，標準誤 {se:.3f}，95% 區間 {100 * e.lo:+.2f}～{100 * e.hi:+.2f}")
for h0 in (0.0, M):
    print(f"  H0：效果 ＝ {h0:.1f}　z ＝ ({d:.2f} − {h0:.1f}) ÷ {se:.3f} ＝ {(d - h0) / se:.2f}，雙尾 p ＝ {est.wrap(d - h0, se).p:.2g}")
r = df.orders.sum() / df.sessions.sum()
sd = 100 * ((df.orders - r * df.sessions) / df.sessions.mean()).std()
print("[每組要幾人] 檢定力 80%")
print(txt.table([[f"{t:.2f}", f"{est.n_per_arm(t, sd):,}", f"{t - M:.2f}" if t > M else "0", f"{est.n_per_arm(t - M, sd):,}" if t > M else "多少人都不夠"] for t in (0.9, 1.2, 1.5, 1.77, 2.5)],
                ["真正的效果", "證明大於 0", "離打平點", "證明大於打平點 0.9"]))
g, R = sim.rng(2), 200_000
print(f"[三種結局] 每種真值 {R:,} 次，看 95% 區間和打平點 0.9 的關係")
rows = []
for n in (20_000, 60_000):
    s = sd * np.sqrt(2 / n)
    for t in (0.0, 0.9, 1.77, 2.5):
        x = g.normal(t, s, R)
        up, down = np.mean(x - Z * s > M), np.mean(x + Z * s < M)
        rows.append([f"{n:,}", f"{t:.2f}", f"{100 * up:.0f}%" if up > 0.05 else f"{100 * up:.1f}%", f"{100 * (1 - up - down):.0f}%", f"{100 * down:.0f}%" if down > 0.05 else f"{100 * down:.1f}%"])
print(txt.table(rows, ["每組幾人", "真值", "整段在上面：做", "跨過去：還不知道", "整段在下面：不做"]))
