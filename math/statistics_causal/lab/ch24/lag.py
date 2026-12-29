"""自相關、有效期數，以及 Newey–West。--wrong：忘記把交叉項乘二，核對會變紅。"""
import sys

import numpy as np
import statsmodels.api as sm
from scipy import stats

from common import PHI, SHOCK, acf, ar1, ar_fit, columns, est, sim, txt, weekly

WRONG = "--wrong" in sys.argv
y, t = weekly(), np.arange(80)
f = est.ols(y, columns(t), se="iid")
raw, left = acf(y, 8), acf(f.resid, 8)
print("[自相關] 80 週的資料")
print(txt.table([[f"隔 {k} 週", f"{raw[k]:+.2f}", f"{left[k]:+.2f}", f"{PHI ** k:.2f}"] for k in (1, 2, 3, 4, 8)], ["", "原始單量", "扣掉趨勢與季節", "工廠的設定 0.55ᵏ"]))


def newey_west(y, X, lags):
    """自己寫的版本：每一期的貢獻 s ＝ X·殘差，相鄰的交叉項也算進去，越遠權重越小。"""
    bread = np.linalg.inv(X.T @ X)
    b = bread @ X.T @ y
    s = X * (y - X @ b)[:, None]
    S = s.T @ s
    for k in range(1, lags + 1):
        cross = s[k:].T @ s[:-k]
        S += (1 - k / (lags + 1)) * (cross if WRONG else cross + cross.T)
    return b, np.sqrt(np.diag(bread @ S @ bread))


X = columns(t)
b, se = newey_west(y, X, 4)
pack = sm.OLS(y, X).fit(cov_type="HAC", cov_kwds=dict(maxlags=4))
print(f"[每週成長] {b[1]:+.3f}；標準誤 傳統 {f.se[1]:.4f}、Newey–West（4 期）{se[1]:.4f}")
same = np.allclose(se, est.newey_west(y, X, 4).se) and np.allclose(se, pack.bse)
_, ase, phi, _, _ = ar_fit(y, X)
print(f"  把記憶寫進模型：φ 估 {phi:.2f}，標準誤 {ase[1]:.4f}")
print(f"  和 est.newey_west、statsmodels 核對：{'一致' if same else '不符'}")

g, R, n = sim.rng(3), 10_000, 80
print(f"[平均值的 95% 區間] {n} 期、每種 {R:,} 次")
rows = []
for phi in (0, 0.3, PHI, 0.8, 0.95):
    x = ar1(g, phi, 1, R, n)
    m, s = x.mean(1), x.std(1, ddof=1)
    k = np.arange(1, n)
    eff = n / (1 + 2 * ((1 - k / n) * float(phi) ** k).sum())
    u = x - m[:, None]
    v = (u * u).sum(1) + sum(2 * (1 - j / 5) * (u[:, j:] * u[:, :-j]).sum(1) for j in range(1, 5))
    rows.append([f"{phi}", f"{eff:.0f}", f"{m.std() / (s.mean() / np.sqrt(n)):.1f} 倍", f"{100 * np.mean(np.abs(m) < stats.t.ppf(.975, n - 1) * s / np.sqrt(n)):.0f}%",
                 f"{100 * np.mean(np.abs(m) < 1.96 * np.sqrt(v) / n):.0f}%"])
print(txt.table(rows, ["記憶 φ", "等於幾期獨立的", "真正的晃動÷公式", "當成獨立：命中", "Newey–West 4 期：命中"]))

def cover(n, reps):
    """斜率的 95% 區間命中率：當成獨立、Newey–West 4／8／12 期；另外回傳雜訊與殘差隔一期的自相關平均。"""
    X = columns(range(n))
    H = np.linalg.inv(X.T @ X)
    E = ar1(g, PHI, SHOCK, reps, n)
    D = E - E @ X @ H @ X.T
    slope, q = (E @ X @ H)[:, 1], D * (X @ H)[:, 1]
    out = [np.abs(slope) < stats.t.ppf(.975, n - 6) * np.sqrt((D ** 2).sum(1) / (n - 6) * H[1, 1])]
    for L in (4, 8, 12):
        v = (q * q).sum(1) + sum(2 * (1 - j / (L + 1)) * (q[:, j:] * q[:, :-j]).sum(1) for j in range(1, L + 1))
        out.append(np.abs(slope) < 1.96 * np.sqrt(v))
    shown = np.mean((D[:, 1:] * D[:, :-1]).sum(1) / (D[:, :-1] ** 2).sum(1))
    return [f"{100 * v.mean():.0f}%" for v in out], shown, E


short, shown, E = cover(80, 4_000)
long, shown2, _ = cover(400, 4_000)
good = [abs(fit[0][1]) < 1.96 * fit[1][1] for fit in (ar_fit(v, X) for v in E[:1_000])]
names = ["當成獨立", "Newey–West 4 期", "Newey–West 8 期", "Newey–West 12 期", "把記憶寫進模型"]
print("[每週成長的 95% 區間] 照工廠的雜訊重做 4,000 次（最後一列 1,000 次），套中真值的比例")
print(txt.table([list(r) for r in zip(names, short + [f"{100 * np.mean(good):.0f}%"], long + ["—"])], ["", "80 週", "400 週"]))
print(f"  真正的記憶 {PHI}，殘差平均顯示：80 週 {shown:.2f}、400 週 {shown2:.2f}")
sys.exit(0 if same else 1)
