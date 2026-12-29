"""護欄：「沒有顯著變差」和「確定沒有變差太多」是兩條規則。客訴率 2%，最多容許多 0.3 個百分點。"""
import numpy as np

from common import Z, est, sim, txt

P, TOL, R = 0.02, 0.003, 100_000
sd = np.sqrt(P * (1 - P))
need = est.n_per_arm(TOL, sd)
print(f"[要幾人] 真的沒變差時，八成機會證明「多不到 0.3 個百分點」：每組 {need:,} 人")
print(f"  如果新版其實會多 0.1 個百分點：每組 {est.n_per_arm(TOL - 0.001, np.sqrt(0.0205 * 0.9795)):,} 人")
g, rows = sim.rng(6), []
for n in (5_000, need):
    for harm in (0.0, 0.003, 0.006):
        a, b = g.binomial(n, P, R) / n, g.binomial(n, P + harm, R) / n
        se = np.sqrt((a * (1 - a) + b * (1 - b)) / n)
        lax, strict = np.mean((b - a) / se < Z), np.mean(b - a + Z * se < TOL)
        f = lambda v: f"{100 * v:.0f}%" if v > 0.095 or v < 0.0005 else f"{100 * v:.1f}%"  # noqa: E731
        rows.append([f"{n:,}", f"+{100 * harm:.1f}", f(lax), f(strict)])
print(txt.table(rows, ["每組幾人", "真正多了（百分點）", "規則一：沒有顯著變差就放行", "規則二：區間上緣低於 0.3 才放行"]))
