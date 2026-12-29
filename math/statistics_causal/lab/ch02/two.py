"""兩個警報都響了：獨立的時候、共用訊號源的時候。"""
import numpy as np

from common import BASE, FALSE, HIT, ppv, sim, txt

N = 20_000_000


def pair(g, n, share):
    """第二個警報有 share 的機會直接抄第一個（同一個訊號源），其餘時候自己判斷。兩個警報單獨看一模一樣。"""
    fraud = g.random(n) < BASE
    p = fraud * HIT + ~fraud * FALSE
    one = g.random(n) < p
    two = np.where(g.random(n) < share, one, g.random(n) < p)
    return fraud, one, two


rows = []
for share in (0.0, 0.1, 0.5, 1.0):
    k = np.zeros(4)  # 兩個都響、其中詐欺；第二個響、其中詐欺
    g = sim.rng(3)
    for r in sim.chunks(N, 1, cells=2_000_000):
        f, a, b = pair(g, r, share)
        k += [(a & b).sum(), (a & b & f).sum(), b.sum(), (b & f).sum()]
    h2, f2 = share * HIT + (1 - share) * HIT ** 2, share * FALSE + (1 - share) * FALSE ** 2
    rows.append([f"{100 * share:.0f}%", f"{100 * k[3] / k[2]:.1f}%", f"{100 * f2:.2f}%", f"{100 * ppv(BASE, h2, f2):.1f}%", f"{100 * k[1] / k[0]:.1f}%"])
print(f"[兩個警報] 每列模擬 {N:,} 單")
print(txt.table(rows, ["共用訊號源", "只看第二個", "正常單兩個都誤響", "都響了是詐欺：公式", "模擬"]))
p = BASE * HIT + (1 - BASE) * FALSE
print("[就算在詐欺單、正常單裡各自獨立，合起來看也不獨立]")
print(f"  第二個響的機會：平常 {100 * p:.2f}%；已知第一個響了 {100 * (BASE * HIT ** 2 + (1 - BASE) * FALSE ** 2) / p:.1f}%")
