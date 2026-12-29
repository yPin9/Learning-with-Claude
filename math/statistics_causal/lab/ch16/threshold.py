"""門檻該多嚴：誤報、每天看、以及警報響了有幾成是真的。"""
import numpy as np
from common import txt
from scipy import stats

R, g = 20_000, np.random.default_rng(16)
daily = np.array([.2, .16, .13, .1, .08, .065, .055, .045, .035, .03, .025, .02, .015, .04])
n = np.round(40_000 * daily / daily.sum()).astype(int)
a = g.binomial(n, 0.5, (R, len(n))).cumsum(1)
z = np.abs(a - n.cumsum() / 2) / np.sqrt(n.cumsum() / 4)
rows = []
for t in (.05, .01, .001, .0005):
    c = stats.norm.ppf(1 - t / 2)
    once, ever = np.mean(z[:, -1] > c), np.mean((z > c).any(1))
    rows.append([f"{t:g}", f"{100 * once:.2f}%", f"{100 * ever:.2f}%", f"{200 * ever:.1f}", f"{100 * .06 / (.06 + .94 * ever):.0f}%"])
print(f"[分組完全正常] 四萬人、14 天，模擬 {R:,} 次")
print(txt.table(rows, ["門檻", "最後看一次", "每天都看", "200 個實驗誤停幾個", "響了是真的"]))
