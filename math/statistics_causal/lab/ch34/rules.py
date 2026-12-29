"""F 要多大？兩個差各是一次常態手氣，手氣的相關是 ρ。真值設 0，算 ±1.96 誤報幾成。再看 40 個弱工具合起來。"""
import numpy as np
from common import load, sim, txt

g, R = np.random.default_rng(341), 400_000
u, v = g.normal(size=(2, R))
rows = []
for F in (2, 5, 10, 30, 104.7, 143):
    cells = []
    for rho in (0.3, 0.565, 0.8, 0.95, 1.0):
        b = np.sqrt(F - 1) + u
        a = rho * u + np.sqrt(1 - rho ** 2) * v
        e = a / b
        cells.append(f"{100 * np.mean(e * e > 1.96 ** 2 * (1 - 2 * rho * e + e * e) / b ** 2):.1f}%")
    rows.append([f"{F}", *cells])
print(f"[一個工具，±1.96 的誤報率，{R:,} 次] 縱：F 的期望值；橫：混淆多嚴重（ρ）")
print(txt.table(rows, ["F", "0.30", "0.565", "0.80", "0.95", "1.00"]))

z, d, y, *_ = load()
V, TRUE, K = np.cov(y[z == 0], d[z == 0]), 0.63, 40  # 手氣的共變異取自沒收到信的人
print(f"[很多封不同文案的信] 真值 {TRUE}；直接比有卡和沒卡 {V[0, 1] / V[1, 1]:.2f}")
rows = []
for name, k, n, push in (("1 封，一次寄 16 萬人", 1, 160_000, 0.01), ("40 封，每封 4,000 人", 40, 4_000, 0.01), ("40 封，每封 4,000 人", 40, 4_000, 0.05)):
    p = np.full((4_000, k, 1), push)
    half = np.concatenate([TRUE * p, p], 2)[:, :, None] + g.multivariate_normal([0, 0], V * 8 / n, (4_000, k, 2))  # 每封切成兩半
    m = half.mean(2)
    e = (m[..., 0] * m[..., 1]).sum(1) / (m[..., 1] ** 2).sum(1)
    s2 = V[0, 0] - 2 * e * V[0, 1] + e * e * V[1, 1]
    se = np.sqrt(s2 * 4 / n / (m[..., 1] ** 2).sum(1))
    split = (half[:, :, 0, 0] * half[:, :, 1, 1] + half[:, :, 1, 0] * half[:, :, 0, 1]).sum(1) / (2 * half[:, :, 0, 1] * half[:, :, 1, 1]).sum(1)
    q = np.quantile(split, [0.05, 0.95])
    rows.append([name, f"{100 * push:.0f}pp", f"{(m[..., 1] ** 2).mean() / (V[1, 1] * 4 / n):.1f}", f"{np.median(e):.2f}", f"{100 * np.mean(np.abs(e - TRUE) < 1.96 * se):.0f}%", *([f"{np.median(split):.2f}", f"{q[0]:.1f}～{q[1]:.1f}"] if k > 1 else ["—", "—"])])
print(txt.table(rows, ["", "每封推力", "每封的 F", "合起來", "±1.96 命中", "切半", "切半：九成落在"]))
