"""設計效應 1＋(m−1)ρ：公式和模擬，以及「等於幾個獨立的人」。"""
from common import np, sim, txt

G, rows = 40, []
for rho in (0.0, 0.01, 0.05, 0.2):
    row = [f"{rho:.2f}"]
    for m in (10, 60, 1500):
        make = lambda g, s: np.sqrt(rho) * g.normal(size=s) + np.sqrt((1 - rho) / m) * g.normal(size=s)  # 每群的平均：共用的部分＋m 人平均後的雜訊
        v = sim.draws(make, lambda a: a.mean(1), 40_000, G, seed=m).var()
        row += [f"{1 + (m - 1) * rho:.1f}", f"{v * G * m:.1f}", f"{G * m / (1 + (m - 1) * rho):,.0f}"]
    rows.append(row + [f"{G / rho:,.0f}" if rho else "沒有上限"])
print("[40 群，每群 m 人] 設計效應：公式、模擬（40,000 次）；等於幾個獨立的人")
print(txt.table(rows, ["ρ", "m=10", "模擬", "等於", "m=60", "模擬", "等於", "m=1,500", "模擬", "等於", "m 無限大"]))
