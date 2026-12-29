"""推力越來越弱。每次 4,000 人、卡的效果固定 0.60。看相除的結果散成什麼樣子，兩種區間各命中幾成。"""
import numpy as np
from common import moments, rejects, safe, sim, txt, world

g = np.random.default_rng(340)
_, need, lam = world._people(g, 200_000)
base = -2.2 + 1.6 * need  # 依賴程度高的人本來就愛辦卡
N, R, TRUE = 4_000, 2_000, 0.60


def once(push):
    i = g.integers(0, len(need), N)
    z = g.integers(0, 2, N).astype(float)
    d = (g.random(N) < world.expit(base[i] + push * z)).astype(float)
    y = g.poisson(lam[i]) + g.poisson(TRUE, N) * d
    return *moments(y, d, z), y[d == 1].mean() - y[d == 0].mean()


rows = []
for push in (1.6, 0.5, 0.25, 0.12, 0.0):
    a, b, vaa, vbb, vab, naive = np.array([once(push) for _ in range(R)]).T
    e, F = a / b, b * b / vbb
    se = np.sqrt((vaa - 2 * e * vab + e * e * vbb) / b ** 2)
    lo, hi, finite = safe(a, b, vaa, vbb, vab)
    q = np.quantile(e, [0.05, 0.95])
    rows.append([f"{100 * b.mean():.1f}", f"{np.median(F):.1f}", f"{np.median(e):.2f}", f"{q[0]:.1f}～{q[1]:.1f}",
                 f"{100 * np.mean(np.abs(e - TRUE) < 1.96 * se):.0f}%", f"{100 * np.mean(~rejects(TRUE, a, b, vaa, vbb, vab)):.0f}%", f"{100 * np.mean(~finite):.0f}%"])
print(f"[{N:,} 人，{R:,} 次，真值 {TRUE:.2f}；直接比有卡和沒卡是 {naive.mean():.2f}]")
print(txt.table(rows, ["辦卡率多幾 pp", "F 中位數", "估計中位數", "九成落在", "±1.96 命中", "逐值檢定命中", "區間無限長"]))
