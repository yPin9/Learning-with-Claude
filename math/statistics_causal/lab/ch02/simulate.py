"""逐單模擬 100 批、每批十萬單，看公式對不對，也看單獨一批會晃多少。"""
import sys

import numpy as np

from common import BASE, FALSE, HIT, orders, ppv, sim, txt

R, N = 100, 100_000


def batch(g):
    fraud, rings = orders(g, N)
    return fraud[rings].mean(), rings[fraud].mean(), rings.sum()


r = sim.repeat(batch, R, seed=2)
want = [HIT, HIT] if "--wrong" in sys.argv else [ppv(), HIT]  # --wrong：把 92% 當成「響了是詐欺」的機率
bad = 0
for name, x, w in (("響了之後是詐欺", r[:, 0], want[0]), ("詐欺單會響", r[:, 1], want[1])):
    se = x.std(ddof=1) / np.sqrt(R)
    ok = abs(x.mean() - w) < 4 * se
    bad += not ok
    print(f"{'ok  ' if ok else '不符'} {name}：模擬 {100 * x.mean():.2f}%（模擬誤差 ±{100 * 1.96 * se:.2f}），公式 {100 * w:.2f}%")
print(f"每批響 {r[:, 2].min():,.0f}～{r[:, 2].max():,.0f} 次；「響了是詐欺」最低 {100 * r[:, 0].min():.1f}%、最高 {100 * r[:, 0].max():.1f}%")
sys.exit(bad > 0)
