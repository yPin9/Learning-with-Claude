"""你的 40 個預測：說的機率和實際發生的比例差多少，跟幾種不動腦的做法比。"""
import sys
from collections import defaultdict
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from ellab.data import rows
from ellab.stats import brier, wilson

F = rows("forecasts")
P, Y = [r["probability"] for r in F], [r["happened"] for r in F]
n, base = len(F), sum(Y) / len(F)

print("[分組] 你說的    發生／筆數   實際   95% 區間（Wilson）")
groups = defaultdict(list)
for p, y in zip(P, Y):
    groups[p].append(y)
for p in sorted(groups):
    g = groups[p]
    lo, hi = wilson(sum(g), len(g))
    print(f"          {p:.0%}      {sum(g):2d}/{len(g):<2d}      {sum(g) / len(g):4.0%}   {lo:.0%}～{hi:.0%}{'' if lo <= p <= hi else '   ← 不含你說的數字'}")
print(f"[整體] 平均說 {np.mean(P):.0%}，發生 {sum(Y)}/{n} = {base:.0%}")
dist = np.array([1.0])
for p in P:  # 如果每個機率都說對了，發生次數的分布
    dist = np.convolve(dist, [1 - p, p])
print(f"  如果你說的機率都準，40 筆裡只發生 {sum(Y)} 筆以下的機會是 {dist[:sum(Y) + 1].sum():.2%}")

print(f"[Brier] 你 {brier(P, Y):.3f}｜永遠說 50% {brier([.5] * n, Y):.3f}｜永遠說 57%（偷看答案） {brier([base] * n, Y):.3f}")
r = np.random.default_rng(2)
gap = (np.array(P) - Y) ** 2 - .25
boot = [r.choice(gap, n).mean() for _ in range(10000)]
print(f"  你比擲硬幣多 {gap.mean():+.3f}，95% 重抽樣區間 {np.percentile(boot, 2.5):+.3f}～{np.percentile(boot, 97.5):+.3f}")
rel = sum(len(g) * (p - np.mean(g)) ** 2 for p, g in groups.items()) / n
res = sum(len(g) * (np.mean(g) - base) ** 2 for g in groups.values()) / n
print(f"  拆開：失準 {rel:.3f} − 分辨力 {res:.3f} + 事情本身的不確定 {base * (1 - base):.3f} = {rel - res + base * (1 - base):.3f}")

print("[依事情的種類]              平均說   發生")
kinds = defaultdict(list)
for x in F:
    kinds[x["claim"]].append(x)
for k, v in sorted(kinds.items(), key=lambda kv: sum(x["happened"] for x in kv[1]) / len(kv[1])):
    print(f"  {k}  {np.mean([x['probability'] for x in v]):4.0%}   {sum(x['happened'] for x in v)}/{len(v)}")

print("[只用當時已經知道結果的同類舊帳來猜]")
mine, old, ys = [], [], []
for x in F:
    past = [z["happened"] for z in kinds[x["claim"]] if z["resolve_by"] <= x["made"]]
    if past:  # 先各加一次成功與失敗，免得一筆就猜 0% 或 100%
        old.append((sum(past) + 1) / (len(past) + 2)); mine.append(x["probability"]); ys.append(x["happened"])
print(f"  有舊帳可查的 {len(ys)} 筆：你 {brier(mine, ys):.3f}｜只看舊帳 {brier(old, ys):.3f}｜永遠說 50% 0.250")
