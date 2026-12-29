"""冪律（Pareto）尾巴：變異存在與不存在，差在哪裡。"""
import numpy as np

from common import misses, txt

rows = []
for a in (1.2, 1.5, 2.5):
    mu, spread = a / (a - 1), []
    for n in (100, 10_000):
        R = 4_000
        make = lambda g, s: (1 - g.random(s)) ** (-1 / a)  # 最小值 1，超過 x 的機率是 x 的 −a 次方
        lo, hi, m = misses(make, mu, n, R, seed=n)
        spread.append(np.subtract(*np.quantile(m, [0.75, 0.25])))
        g = np.random.default_rng(n + 1)
        top = np.mean([x.max() / x.sum() for x in (make(g, n) for _ in range(500))])
        rows.append([f"{a}", "無限大" if a <= 2 else "有限", f"{n:,}", f"{100 * (1 - lo - hi):.0f}%", f"{100 * top:.0f}%" if n == 100 else f"{100 * top:.1f}%",
                     "" if n == 100 else f"1/{spread[0] / spread[1]:.1f}"])
print("每列 4,000 次；人數變一百倍，照 √n 晃動應該縮成 1/10")
print(txt.table(rows, ["指數 α", "變異數", "幾人", "95% 區間命中", "最大一人占總和", "晃動縮成"]))
