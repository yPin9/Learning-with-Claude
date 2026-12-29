"""很多小影響：用加的變常態，用乘的變對數常態。"""
import numpy as np

from common import sim, skew, spark, txt

g = sim.rng(5)
push = np.exp(g.uniform(-0.45, 0.45, (400_000, 12)))  # 十二個因素，各讓金額變成 0.64 倍到 1.57 倍之間
add = 230 + (230 * (push - 1)).sum(axis=1)
mul = 230 * push.prod(axis=1)
shape = lambda x, lo, hi: spark(np.histogram(np.clip(x, lo, hi), 41, (lo, hi))[0])  # noqa: E731
rows = [("用加的", add), ("用乘的", mul), ("用乘的，再取 log", np.log(mul))]
for name, x in rows:
    lo, hi = (0, 2000) if name == "用乘的" else np.quantile(x, [0.001, 0.999])
    print(f"  {txt.pad(name, 16)} │{shape(x, lo, hi)}│ 偏態 {skew(x):+.2f}")
mu, s = np.log(230), 0.8
z = np.exp(g.normal(mu, s, 2_000_000))
print(f"[對數常態] log 的平均 log(230)、標準差 {s}")
print(txt.table([["中位數", "e^μ", f"{np.exp(mu):.0f}", f"{np.median(z):.0f}"], ["平均", "e^(μ＋σ²/2)", f"{np.exp(mu + s * s / 2):.0f}", f"{z.mean():.0f}"],
                 ["幾何平均", "e^μ", f"{np.exp(mu):.0f}", f"{np.exp(np.log(z).mean()):.0f}"]], ["", "公式", "算出來", "模擬"]))
