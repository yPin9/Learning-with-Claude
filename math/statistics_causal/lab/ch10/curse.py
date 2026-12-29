"""贏家詛咒：只看顯著的結果，估計值被放大幾倍、方向錯幾成。"""
import numpy as np
from scipy import stats

from common import Z, experiments, orders_pmf, sim, txt

k, p0, p1 = orders_pmf()
true, n, R = float(k @ p1 - k @ p0), 2_000, 200_000
g = sim.rng(3)
d, se = experiments(k, p0, p1, n, R, g)
sig = np.abs(d / se) > Z
print(f"[每組 {n:,} 人] 真值 {true:+.3f}，做 {R:,} 次；全部的平均估計 {d.mean():+.3f}")
print(txt.hist(d[sig], bins=11, lo=-0.135, hi=0.195, cols=36, mark={"真值": true}, fmt="{:>+7.3f}"))
print(f"  上圖只有顯著的 {100 * sig.mean():.1f}%：絕對值平均 {np.abs(d[sig]).mean():.3f}，是真值的 {np.abs(d[sig]).mean() / true:.1f} 倍；最小的也有 {np.abs(d[sig]).min() / true:.1f} 倍；{100 * (d[sig] < 0).mean():.1f}% 方向相反")


def design(s):
    """真正的效果是 s 個標準誤時：(檢定力, 放大倍數, 方向錯的比例)。直接積分，不用模擬。"""
    hi, lo = stats.norm.sf(Z - s), stats.norm.cdf(-Z - s)
    size = s * hi + stats.norm.pdf(Z - s) + stats.norm.pdf(Z + s) - s * lo  # E[|估計|，而且顯著]
    return hi + lo, size / (hi + lo) / s, lo / (hi + lo)


print("[檢定力、放大倍數、方向錯誤] 公式對 400 萬次模擬")
rows = []
for want in (0.06, 0.10, 0.20, 0.35, 0.50, 0.80, 0.95):
    s = stats.norm.ppf(want) + Z if want >= 0.2 else np.interp(want, *(lambda v: ([design(x)[0] for x in v], v))(np.linspace(0.01, 1.5, 3_000)))
    pw, mag, sign = design(s)
    z = g.normal(s, 1, 4_000_000)
    m = np.abs(z) > Z
    rows.append([f"{100 * pw:.0f}%", f"{s:.2f}", f"{mag:.2f}", f"{np.abs(z[m]).mean() / s:.2f}", f"{100 * sign:.1f}%", f"{100 * (z[m] < 0).mean():.1f}%"])
print(txt.table(rows, ["檢定力", "效果是幾個標準誤", "放大幾倍", "（模擬）", "方向相反", "（模擬）"]))

na, nb, ka, kb = 445, 474, 32, 53
pa = ka / na
s = np.sqrt(pa * (1 - pa) * (1 / na + 1 / nb))
print(f"[圓角按鈕] 原研究 {na} 對 {nb} 次造訪，點擊率 {100 * pa:.2f}% → {100 * kb / nb:.2f}%（{100 * (kb / nb / pa - 1):+.0f}%）")
print(f"  要顯著，至少得量到 {100 * Z * s / pa:+.0f}%")
for lift in (0.02, 0.0021):
    pos = stats.norm.sf(Z - lift * pa / s)
    mean = lift * pa / s + stats.norm.pdf(Z - lift * pa / s) / pos
    print(f"  如果真正的提升是 {100 * lift:.2f}%：量到顯著變好的機會 {100 * pos:.1f}%，那時平均會量到 {100 * mean * s / pa:+.0f}%，放大 {mean * s / pa / lift:.0f} 倍")
