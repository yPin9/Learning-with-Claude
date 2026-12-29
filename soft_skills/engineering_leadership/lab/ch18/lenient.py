"""面試官的鬆緊：差多少、什麼時候會影響結果、怎麼校正。"""
import itertools

import numpy as np
from panel import NAMES, load, top

cands, raters, qs, S, G = load()
M = S.mean(2)                                   # 候選人 × 面試官：四題平均
print("[鬆緊] 四題平均，14 位候選人")
for j, r in enumerate(raters):
    print(f"  {NAMES[r]:<4}{M[:, j].mean():.2f}（和四人平均差 {M[:, j].mean() - M.mean():+.2f}）｜給 3.5 以上的有 {(M[:, j] >= 3.5).sum():2d} 位")

full = set(top(M.mean(1)))
print("[每個人都面到每一位] 前四名：" + " ".join(cands[i] for i in top(M.mean(1))) + "；扣掉鬆緊再排：" + " ".join(cands[i] for i in top((M - M.mean(0)).mean(1))))


def fit(mask):
    """分數＝候選人＋面試官鬆緊，用看得到的格子做最小平方。回傳候選人的估計值。"""
    n, k = mask.shape
    A, y = [], []
    for i, j in zip(*np.nonzero(mask)):
        row = np.zeros(n + k); row[i] = 1; row[n + j] = 1
        A.append(row); y.append(M[i, j])
    A.append(np.r_[np.zeros(n), np.ones(k)]); y.append(0)       # 鬆緊加起來是 0
    return np.linalg.lstsq(np.array(A), np.array(y), rcond=None)[0][:n]


pairs = list(itertools.combinations(range(4), 2))
r = np.random.default_rng(18)
hit = {"直接平均": [], "校正鬆緊": []}
gap = {"直接平均": [], "校正鬆緊": []}
truth = M.mean(1)
for _ in range(2000):
    mask = np.zeros_like(M, bool)
    for i in range(len(cands)):
        mask[i, list(pairs[r.integers(6)])] = True
    for name, est in (("直接平均", (M * mask).sum(1) / mask.sum(1)), ("校正鬆緊", fit(mask))):
        hit[name].append(len(full & set(top(est))))
        gap[name].append(np.abs((est - est.mean()) - (truth - truth.mean())).mean())
print("[每位只由隨機兩人面] 重複 2000 次，和四人都面的結果比")
for name in hit:
    print(f"  {name}  前四名平均對到 {np.mean(hit[name]):.1f} 位｜每位的分數平均差 {np.mean(gap[name]):.2f} 分")
