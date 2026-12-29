"""整體印象那一欄，量到的是什麼？"""
import numpy as np
from panel import NAMES, corr, corr_ci, load, top

cands, raters, qs, S, G = load()
M = S.mean(2)
q, g = M.mean(1), G.mean(1)
lo, hi = corr_ci(q, g)
print(f"[四人平均] 四題平均和整體印象的相關 {corr(q, g):.2f}（95% 區間 {lo:.2f}～{hi:.2f}，14 人）")
print("[面試官之間] 每個人和另外三人平均的相關")
for j, r in enumerate(raters):
    rest = [k for k in range(4) if k != j]
    print(f"  {NAMES[r]:<4}四題平均 {corr(M[:, j], M[:, rest].mean(1)):.2f}｜整體印象 {corr(G[:, j], G[:, rest].mean(1)):.2f}｜自己的印象和自己的四題 {corr(G[:, j], M[:, j]):.2f}")
print("[落差最大的四位]  四題平均  整體印象")
for i in np.argsort(-np.abs((q - q.mean()) - (g - g.mean())))[:4]:
    print(f"  {cands[i]}              {q[i]:.2f}      {g[i]:.2f}")
print("前四名  看四題：" + " ".join(cands[i] for i in top(q)) + "｜看整體印象：" + " ".join(cands[i] for i in top(g)))
