"""收縮因子：試遍 0% 到 100% 的「信自己幾成」，看誤差最小的是不是 組間 ÷ (組間 ＋ 雜訊)。"""
import numpy as np

from common import sim, stats, txt

a, b, R = 4, 26, 400_000
m, B = a / (a + b), stats.beta(a, b).var()
inside = m - (m ** 2 + B)                       # E[p(1−p)]：一張單子的平均雜訊
print(f"[Beta(4, 26) 的世界] 組間變異 B {B:.5f}，一張單子的雜訊 {inside:.5f}，相除 ＝ {inside / B:.1f} 張")
g, w, rows = sim.rng(4), np.linspace(0, 1, 101), []
for n in (3, 10, 30, 100, 480):
    p = g.beta(a, b, R)
    x = g.binomial(n, p) / n
    miss = [np.sqrt(np.mean((m + v * (x - m) - p) ** 2)) for v in w]
    own, best = np.sqrt(np.mean((x - p) ** 2)), int(np.argmin(miss))
    rows.append([n, f"{B / (B + inside / n):.1%}", f"{n / (n + a + b):.1%}", f"{w[best]:.0%}", f"{own:.3f}", f"{np.sqrt(B):.3f}", f"{miss[best]:.3f}"])
print(txt.table(rows, ["單數", "B÷(B＋雜訊/n)", "n÷(n＋30)", "試出來最好的", "全信自己", "全信大家", "收縮"]))
