"""A/A 的 p 值長什麼樣：正常的指標、有一位巨鯨的指標。"""
import numpy as np
from history import people
from xp import assign, est, txt, world

R, base = 1_000, people()
df, _ = world.checkout_ab(n=5_000, effect=0, seed=38)
spend = df.spend.to_numpy(float)
whale = spend.copy()
whale[7] = 600_000  # 一個企業帳號，幫全公司訂便當


arms = [assign(f"w-{i}", base["user"]) for i in range(R)]


for name, y in (("每人金額", spend), ("每人金額，多了一位 60 萬的企業帳號", whale), ("同上，每人封頂 5,000 元", np.minimum(whale, 5_000))):
    p = np.array([est.diff(y[a == 0], y[a == 1]).p for a in arms])
    print(f"[{name}] {R:,} 次 A/A 的 p 值；p < 0.05 占 {100 * np.mean(p < .05):.1f}%；平不平的 p ＝ {est.stats.kstest(p, 'uniform').pvalue:.1g}")
    print(txt.hist(p, bins=10, lo=0, hi=1, cols=30, fmt="{:>6.1f}"))
