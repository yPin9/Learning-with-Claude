"""同一個檢定的三種算法。"""
import numpy as np
from common import est, heads, txt, world
from scipy import stats

df, _ = world.checkout_ab(drop=0.35)
o0, o1 = heads(df.arm)
n = o0 + o1
z = (o1 - n / 2) / np.sqrt(n * 0.5 * 0.5)
chi = (o0 - n / 2) ** 2 / (n / 2) + (o1 - n / 2) ** 2 / (n / 2)
print(f"舊版 {o0:,} 人、新版 {o1:,} 人，期望各 {n / 2:,.0f}；新版占 {100 * o1 / n:.2f}%")
print(f"  z ＝ {z:.3f}，z² ＝ {z * z:.3f}")
print(f"  卡方 ＝ {chi:.3f}")
print(f"  p：由 z {2 * stats.norm.sf(abs(z)):.2g}、由卡方 {stats.chi2.sf(chi, 1):.2g}、est.srm {est.srm([o0, o1]):.2g}")
rows = []
for m in (2_000, 20_000, 200_000, 2_000_000):
    lost = (stats.norm.ppf(1 - .001 / 2) + stats.norm.ppf(.8)) * np.sqrt(2 / m)
    rows.append([f"{m:,}", f"{100 * lost:.1f}%", f"{lost * m:,.0f}"])
print("[單邊少掉多少人才看得到] 門檻 p < 0.001、八成的機會響")
print(txt.table(rows, ["每組人數", "少掉的比例", "少掉的人數"]))
