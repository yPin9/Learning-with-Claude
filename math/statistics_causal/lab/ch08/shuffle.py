"""排列檢定：重抽的是標籤，不是人。"""
import numpy as np

from common import est, sim, txt, world

df, _ = world.checkout_ab()
g = sim.rng(71)
pick = df.iloc[g.choice(len(df), 4_000, replace=False)]
a, b = pick.orders[pick.arm == 0].to_numpy(float), pick.orders[pick.arm == 1].to_numpy(float)
obs, x = b.mean() - a.mean(), np.r_[a, b]
perm = np.empty(5_000)
for r in range(5_000):
    p = g.permutation(x)  # 把兩組的人混在一起，重新發標籤
    perm[r] = p[len(a):].mean() - p[:len(a)].mean()
boot = np.array([b[g.integers(0, len(b), len(b))].mean() - a[g.integers(0, len(a), len(a))].mean() for _ in range(5_000)])
print(f"[一頁結帳，抽 4,000 人] 每人單數差 {obs:+.3f}")
lo, hi = -0.15, 0.25
for name, d in (("自助法（各組自己重抽）", boot), ("排列（標籤重發）", perm)):
    print(f"  {name}：中心 {d.mean():+.3f}、標準差 {d.std():.3f}")
    print(txt.hist(d, bins=8, lo=lo, hi=hi, cols=30, mark={"0": 0.0001, "看到的差": obs}, fmt="{:>+7.2f}"))
q = np.quantile(boot, [0.025, 0.975])
p = (np.sum(np.abs(perm) >= abs(obs)) + 1) / 5_001
print(f"  自助法 95% 區間 {q[0]:+.3f}～{q[1]:+.3f}；排列 p ＝ {p:.3f}；est.permute {est.permute(a, b):.3f}；t 檢定 {est.diff(a, b).p:.3f}")
