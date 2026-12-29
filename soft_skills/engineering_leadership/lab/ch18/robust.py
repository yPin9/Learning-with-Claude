"""名次有多穩？換掉一位面試官、拿掉一題，再重抽面試官與題目。"""
import numpy as np
from panel import NAMES, load, top

cands, raters, qs, S, G = load()
base = S.mean((1, 2))
show = lambda s: " ".join(cands[i] for i in top(s))
print(f"[全部] {show(base)}")
for j, r in enumerate(raters):
    print(f"  少了{NAMES[r]}：{show(np.delete(S, j, 1).mean((1, 2)))}")
for k, name in enumerate(qs):
    print(f"  拿掉 {name}：{show(np.delete(S, k, 2).mean((1, 2)))}")
r = np.random.default_rng(4)
ranks, inside = [], np.zeros(len(cands))
for _ in range(4000):
    s = S[:, r.integers(0, 4, 4)][:, :, r.integers(0, 4, 4)].mean((1, 2)) + r.normal(0, 1e-6, len(cands))
    o = np.argsort(-s); rk = np.empty(len(cands), int); rk[o] = np.arange(1, len(cands) + 1)
    ranks.append(rk); inside[o[:4]] += 1
ranks = np.array(ranks)
print("[重抽面試官與題目 4000 次] 名次的 90% 範圍｜進前四名的比例")
for i in np.argsort(-base):
    a, b = np.percentile(ranks[:, i], [5, 95])
    print(f"  {cands[i]}  平均 {base[i]:.2f}  第 {a:.0f}～{b:.0f} 名｜{inside[i] / 4000:4.0%}")
