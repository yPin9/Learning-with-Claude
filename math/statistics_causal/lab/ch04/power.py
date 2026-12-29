"""冪律：越紅越多人選。以及怎麼分辨冪律和對數常態。"""
import numpy as np
from scipy import stats

from common import sim, txt

g = sim.rng(6)
N, NEW = 400_000, 0.10


def shops(copy):
    """一張一張來的單：一成去新開的店。其餘：copy=True 抄一張舊單的店（越紅越常被抄），否則在現有的店裡隨便挑。"""
    fresh, u = g.random(N) < NEW, g.random(N)
    shop, m = np.zeros(N, int), 1
    for i in range(1, N):
        if fresh[i]:
            shop[i], m = m, m + 1
        else:
            shop[i] = shop[int(u[i] * i)] if copy else int(u[i] * m)
    return np.bincount(shop)


def left(x, at):
    """超過 at 的占幾成。"""
    return np.array([(x >= a).mean() for a in at])


rich, fair = shops(True), shops(False)
print(f"[兩座城市] 各 {N:,} 張單、約 {len(rich):,} 家店，平均每家 {N / len(rich):.0f} 單")
print(txt.table([[k, f"{np.median(c):.0f}", f"{c.max():,}", f"{100 * np.sort(c)[::-1][:len(c) // 100].sum() / N:.0f}%"]
                 for k, c in (("隨便挑一家", fair), ("照別人點過的挑", rich))], ["", "中位數", "最大的店", "前 1% 的店占"]))

at = np.array([8, 16, 32, 64, 128, 256])
logn = np.exp(g.normal(np.log(3), 1.35, len(rich) * 20))
rows = []
for k, x in (("照別人點過的挑", rich), ("對數常態", logn)):
    p = left(x, at)
    rows.append([k] + [f"{100 * b / a:.0f}%" for a, b in zip(p, p[1:])])
print("[門檻加倍，剩幾成] 超過 16 的 ÷ 超過 8 的，依此類推")
print(txt.table(rows, [""] + [f"{a}→{b}" for a, b in zip(at, at[1:])]))
big = rich[rich >= 16]
hill = len(big) / np.log(big / 15.5).sum()  # 整數資料，門檻退半格
print(f"[指數] 從 16 單以上的 {len(big):,} 家估 α ＝ {hill:.2f}；理論 1 ÷ (1 − {NEW}) ＝ {1 / (1 - NEW):.2f}；每加倍剩 2^(−α) ＝ {100 * 2 ** -hill:.0f}%")

print("[離中心很遠的地方] 三種分布的中位數都換算成 1")
law = lambda a: lambda x: 0.5 * x ** -a  # noqa: E731
norm = lambda x: stats.norm.sf((x - 1) / 0.5)  # noqa: E731
lgn = lambda x: stats.norm.sf(np.log(x) / 0.8)  # noqa: E731


def one_in(p):
    return "幾乎不會" if p < 1e-12 else f"{100 * p:.1f}%" if p > 0.001 else f"{1 / p:,.0f} 分之一" if p > 1e-6 else f"{1 / p / 1e8:.0f} 億分之一"


print(txt.table([[k] + [one_in(f(x)) for x in (2, 5, 10, 100)] for k, f in (("常態（標準差 0.5）", norm), ("對數常態（0.8）", lgn), ("冪律 α＝1.5", law(1.5)))],
                ["超過中位數的", "2 倍", "5 倍", "10 倍", "100 倍"]))
