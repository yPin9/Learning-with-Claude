"""只把顯著的結果拿出來講，區間還剩幾成套中。"""
import numpy as np
from scipy import stats

from common import sim, txt

g, z, rows = sim.rng(12), stats.norm.ppf(0.975), []
for pw in (0.05, 0.20, 0.50, 0.80, 0.95):
    d = 0.0 if pw == 0.05 else z + stats.norm.ppf(pw)  # 真正的效果是幾個標準誤
    x = d + g.normal(size=2_000_000)
    hit, sig = np.abs(x - d) <= z, np.abs(x) > z
    rows.append([f"{d:.2f}", f"{100 * sig.mean():.0f}%", f"{100 * hit.mean():.0f}%", f"{100 * hit[sig].mean():.0f}%"])
print(txt.table(rows, ["真正的效果（標準誤）", "多常顯著", "全部的區間套中", "只看顯著的，套中"]))
