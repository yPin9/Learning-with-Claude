"""同樣 2,000 人，重抽一萬次籤。"""
import numpy as np
from common import complete, diff, neyman, roster, sim, txt

R = 10_000
df, y0, y1 = roster()
n, tau = len(y0), (y1 - y0).mean()
stat = lambda z: np.array([diff(z, y0, y1), (z @ y0 - (1 - z) @ y0) / (n / 2), neyman(z, y0, y1)])
got, bias, se = sim.draws(lambda g, s: complete(g, *s), stat, R, n, seed=1)
print(f"[名單] {n:,} 人，這群人真正的平均效果 {tau:.3f}")
chosen = df.card.to_numpy() == 1
print(f"  自己決定要不要辦：選擇偏誤 {y0[chosen].mean() - y0[~chosen].mean():+.2f}")
print(f"  抽籤 {R:,} 次：選擇偏誤平均 {bias.mean():+.3f}，但單次會在 {np.quantile(bias, .025):+.2f}～{np.quantile(bias, .975):+.2f} 之間晃")
print("[抽籤量到的差距]")
print(txt.hist(got, bins=11, lo=0.05, hi=1.15, fmt="{:>6.2f}", mark={"真正的效果": tau}))
print(f"  平均 {got.mean():.3f}（模擬誤差 {got.std() / np.sqrt(R):.3f}）")
m, d = y0 + y1, y1 - y0
print("[晃多大]")
print(txt.table([["一萬次的標準差", f"{got.std(ddof=1):.4f}"],
                 ["公式 √(S²(Y0+Y1)/n)", f"{np.sqrt(m.var(ddof=1) / n):.4f}"],
                 ["Neyman 標準誤（平均）", f"{np.sqrt((se ** 2).mean()):.4f}"],
                 ["公式忽略的 S²(效果)/n，開根號", f"{np.sqrt(d.var(ddof=1) / n):.4f}"]]))
cover = sim.rate(np.abs(got - tau) < 1.96 * se)
print(f"  95% 區間蓋到真值 {100 * cover[0]:.1f}% ± {100 * cover[1]:.1f}")
