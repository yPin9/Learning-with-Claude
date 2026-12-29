"""二項、卜瓦松，以及真實的單數為什麼比卜瓦松更散。加 --wrong 會忘記乘上排法的數目。"""
import math
import sys

import numpy as np

from common import binom, control, poisson, sim, txt

WRONG = "--wrong" in sys.argv
if WRONG:
    binom = lambda k, n, p: p ** k * (1 - p) ** (n - k)  # noqa: E731

g, bad = sim.rng(4), 0
print("[二項] 10 位使用者，每人這週下單的機率 0.3，剛好 k 人下單")
x = (g.random((400_000, 10)) < 0.3).sum(axis=1)
rows = []
for k in range(6):
    f, m = binom(k, 10, 0.3), (x == k).mean()
    ok = abs(f - m) < 5 * math.sqrt(m * (1 - m) / len(x))
    bad += not ok
    rows.append([str(k), str(math.comb(10, k)), f"{100 * f:.1f}%", f"{100 * m:.1f}%", "ok" if ok else "不符"])
print(txt.table(rows, ["k", "排法", "公式", "模擬", ""]))
print(f"  平均：公式 {10 * 0.3:.2f}、模擬 {x.mean():.2f}；標準差：公式 {math.sqrt(10 * 0.3 * 0.7):.2f}、模擬 {x.std():.2f}")
if WRONG:
    sys.exit(bad > 0)

print("[卜瓦松] 平均都是 3 件，切得越細、每格機率越小，二項就變成同一條")
rows = [[f"{n:,} × {3 / n:g}"] + [f"{100 * binom(k, n, 3 / n):.1f}%" for k in (0, 1, 3, 6, 9)] + [f"{3 * (1 - 3 / n):.2f}"] for n in (10, 100, 10_000)]
rows.append(["卜瓦松(3)"] + [f"{100 * poisson(k, 3):.1f}%" for k in (0, 1, 3, 6, 9)] + ["3.00"])
print(txt.table(rows, ["n × p", "0 件", "1 件", "3 件", "6 件", "9 件", "變異數"]))

o = control().orders.to_numpy()
lam = o.mean()
print(f"[過度離散] {len(o):,} 人的兩週單數：平均 {lam:.2f}、變異數 {o.var():.2f}（卜瓦松會相等）")
rows = []
for k in (0, 2, 4, 6, 8):
    real = (o == k).mean() if k < 8 else (o >= 8).mean()
    want = poisson(k, lam) if k < 8 else 1 - sum(poisson(j, lam) for j in range(8))
    rows.append([f"{k} 單" + (" 以上" if k == 8 else ""), f"{len(o) * want:,.0f}", f"{len(o) * real:,.0f}", f"{real / want:.1f}"])
print(txt.table(rows, ["", "卜瓦松說有幾人", "實際幾人", "倍數"]))
between = o.var() - lam  # 卜瓦松解釋不了的部分，算在「每個人習慣不同」頭上
rate = g.gamma(lam ** 2 / between, between / lam, 1_000_000)  # 平均是 lam、變異數是 between 的正數
mix = g.poisson(rate)
print(f"[機制] 每人習慣不同，再各自擲：變異 {mix.var():.2f} ＝ 組內 {rate.mean():.2f} ＋ 組間 {rate.var():.2f}；8 單以上 {len(o) * (mix >= 8).mean():.0f} 人")
