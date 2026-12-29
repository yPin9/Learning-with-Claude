"""把 Ch 9 的一千個點子交給 BH；以及它的保證到哪裡為止。"""
import numpy as np

from common import Z, sim, txt, two_sided
from compare import verdicts

g, R = sim.rng(5), 2_000
good = np.arange(1_000) < 100
p = two_sided(g.normal(size=(R, 1_000)) + (Z + 0.8416) * good)
print("[Ch 9 的一千個點子] 一百個有用，單獨看的檢定力 80%；2,000 次的平均")
rows = []
v = verdicts(p)
s = np.sort(p, axis=1)
below = s <= 0.20 * np.arange(1, 1_001) / 1_000
k = np.where(below.any(1), 1_000 - np.argmax(below[:, ::-1], axis=1), 0)
v["BH，容許 20%"] = p <= np.where(k > 0, np.take_along_axis(s, np.maximum(k - 1, 0)[:, None], 1)[:, 0], -1)[:, None]
for name in ("不校正", "Bonferroni", "BH", "BH，容許 20%"):
    d = v[name]
    f, t = d[:, ~good].sum(1), d[:, good].sum(1)
    fdp = f / np.maximum(f + t, 1)
    rows.append([name if name != "BH" else "BH，容許 5%", f"{t.mean():.0f}", f"{f.mean():.1f}", f"{100 * fdp.mean():.1f}%", f"{100 * np.quantile(fdp, 0.05):.0f}%～{100 * np.quantile(fdp, 0.95):.0f}%"])
print(txt.table(rows, ["做法", "找到有用的", "混進沒用的", "沒用的占（平均）", "單次的範圍（中間九成）"]))

print("[灌水] 二十個沒用的指標，另外加進幾個一定會顯著的；4,000 次")
rows = []
for sure in (0, 5, 20, 60):
    z = g.normal(size=(4_000, 20 + sure))
    z[:, 20:] += 12
    d = verdicts(two_sided(z))["BH"]
    f = d[:, :20].sum(1)
    rows.append([str(sure), f"{100 * (f > 0).mean():.0f}%", f"{100 * (f / np.maximum(d.sum(1), 1)).mean():.1f}%"])
print(txt.table(rows, ["加進幾個", "二十個沒用的裡至少一個過關", "全部宣布的裡錯的占"]))
