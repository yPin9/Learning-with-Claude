"""換了估計目標，結論可以相反。新版讓大戶買更多、讓其他人買少一點（自製機制，不是工廠的預設）。"""
import numpy as np

from common import sim, spend, txt

y = spend()
big, cap = np.quantile(y, 0.97), np.quantile(y, 0.95)
new = np.where(y > big, y * 1.6, y * 0.96)
print(f"[機制] 消費超過 {big:,.0f} 的 3% 多花六成，其餘的人少花 4%；變少的人占 {100 * ((y > 0) & (y <= big)).mean():.0f}%")
N, R = 20_000, 2_000


def z(g, f):
    """一次實驗：兩組各抽 N 人，算新版 − 舊版是幾個標準誤。"""
    a, b = f(y[g.integers(0, len(y), N)]), f(new[g.integers(0, len(y), N)])
    return (b.mean() - a.mean()) / np.sqrt(a.var() / N + b.var() / N)


rows = []
for k, f in (("平均", lambda v: v), ("封頂在 P95 的平均", lambda v: np.minimum(v, cap))):
    v = sim.repeat(lambda g: z(g, f), R, seed=9)
    rows.append([k, f"{f(new).mean() - f(y).mean():+.1f}", f"{100 * (v > 1.96).mean():.0f}%", f"{100 * (v < -1.96).mean():.0f}%", f"{100 * (np.abs(v) <= 1.96).mean():.0f}%"])
rows.append(["中位數", f"{np.median(new) - np.median(y):+.1f}", "", "", ""])
print(f"[同一個實驗，每組 {N:,} 人，重做 {R:,} 次]")
print(txt.table(rows, ["比什麼", "真正的差", "判新版較好", "判新版較差", "看不出來"]))
gain = new.mean() - y.mean()
print(f"[錢] 每人多 {gain:.1f} 元 × 60 萬人 ＝ 每兩週多 {gain * 60:,.0f} 萬元")
