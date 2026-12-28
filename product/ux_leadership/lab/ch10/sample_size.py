"""卡片分類要幾個人？從 168 位合成參與者抽小樣本，看相似度矩陣和全體有多像。"""
import sys
import numpy as np
sys.path.insert(0, "ch10")
from gen import CARDS, sort_cards

rng = np.random.default_rng(7)
people = sort_cards(rng, 168)
C = list(CARDS)
iu = np.triu_indices(len(C), 1)
same = np.array([[[p[a] == p[b] for b in C] for a in C] for p in people], float)[:, iu[0], iu[1]]
full = same.mean(0)
for n in (5, 15, 30):
    r = [np.corrcoef(same[rng.choice(168, n, replace=False)].mean(0), full)[0, 1] for _ in range(500)]
    print(f"  {n:>2} 人：和全體的相關平均 {np.mean(r):.2f}，最差的 5% 低於 {np.quantile(r, .05):.2f}")
