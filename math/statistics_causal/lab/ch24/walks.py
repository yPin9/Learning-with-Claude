"""兩條各走各的線，為什麼會「顯著相關」。"""
import numpy as np
from scipy import stats

from common import PHI, ar1, est, sim, txt, weekly


def fans(seed):
    """官方帳號追蹤人數（千人）：每週淨增加的人數和單量完全無關。"""
    return 52 + np.cumsum(np.random.default_rng([24, seed]).normal(0.35, 0.9, 80))


y, x = weekly(), fans(4)
r = np.corrcoef(x, y)[0, 1]
e = est.ols(y, np.column_stack([x, np.ones(80)]), se="iid").at(0)
print("[簡報] ●＝每週單量，○＝追蹤人數（各自縮放）")
z = lambda v: (v - v.mean()) / v.std()  # noqa: E731
print(txt.line({"○": z(x), "●": z(y)}, rows=10, cols=80, fmt="{:>5.1f}"))
print(f"  相關 {r:.2f}、R² {100 * r * r:.0f}%；多一千人追蹤，每週多 {e.est:.2f} 千單（{e.lo:.2f}～{e.hi:.2f}），p={e.p:.0e}")
dx, dy = np.diff(x), np.diff(y)
d = est.ols(dy, np.column_stack([dx, np.ones(79)]), se="iid").at(0)
print(f"  改看每週的變化：相關 {np.corrcoef(dx, dy)[0, 1]:+.2f}，{d.est:+.2f} 千單（{d.lo:+.2f}～{d.hi:+.2f}），p={d.p:.2f}")
hit = [est.ols(y, np.column_stack([fans(s), np.ones(80)]), se="iid").at(0).p < 0.05 for s in range(1000)]
print(f"  重新產生 1,000 條無關的追蹤人數：{100 * np.mean(hit):.0f}% 和單量「顯著相關」")


def slope_test(a, b, t=None):
    """每列一組 (a, b)。回傳 (R², |t| 是否超過 5% 門檻)。給 t 就先各自扣掉直線趨勢。"""
    k = 2
    if t is not None:
        c = np.column_stack([np.ones(a.shape[1]), t])
        a, b = (v - v @ c @ np.linalg.inv(c.T @ c) @ c.T for v in (a, b))
        k = 3
    a, b = a - a.mean(1, keepdims=True), b - b.mean(1, keepdims=True)
    s = (a * b).sum(1) / (a * a).sum(1)
    u = b - s[:, None] * a
    n = a.shape[1]
    se = np.sqrt((u * u).sum(1) / (n - k) / (a * a).sum(1))
    return 1 - (u * u).sum(1) / (b * b).sum(1), np.abs(s / se) > stats.t.ppf(0.975, n - k)


g, rows = sim.rng(1), []
for n in (20, 50, 80, 200, 800):
    R = 10_000 if n <= 200 else 3_000
    a, b = (np.cumsum(g.normal(size=(R, n)), 1) for _ in range(2))
    (r2, bad), (d2, ok) = slope_test(a, b), slope_test(np.diff(a), np.diff(b))
    rows.append([f"{n} 期", f"{100 * bad.mean():.0f}%", f"{r2.mean():.2f}", f"{100 * (r2 > 0.5).mean():.0f}%", f"{100 * ok.mean():.1f}%", f"{d2.mean():.3f}"])
print("[兩條獨立的隨機漫步]")
print(txt.table(rows, ["長度", "顯著", "平均 R²", "R² 過半", "改看變化：顯著", "平均 R²"]))
print("[三種處理] 兩條無關的線，80 期，各 10,000 次；判成「顯著相關」的比例")
t = np.arange(80.0)
walk = [np.cumsum(g.normal(size=(10_000, 80)), 1) + 0.35 * t for _ in range(2)]
flat = [ar1(g, PHI, 1, 10_000, 80) + 0.35 * t for _ in range(2)]
rows = [[name] + [f"{100 * slope_test(*v)[1].mean():.0f}%" for v in ((a, b), (a, b, t), (np.diff(a), np.diff(b)))]
        for name, (a, b) in (("繞著直線晃", flat), ("隨機漫步＋漂移", walk))]
print(txt.table(rows, ["線是怎麼來的", "直接相關", "扣掉直線", "看變化"]))
