"""親手撈一次：新版什麼都沒改，用二十種看法找「顯著」。"""
import numpy as np

from common import est, relabel, sim, txt, two_sided, views, world

print("[新版什麼都沒改] 五次實驗，各 10,000 人，每次都用二十種看法，挑 p 最小的那個")
rows = []
for seed in range(1, 6):
    df, _ = world.checkout_ab(n=10_000, effect=0, seed=seed)
    arm = df.arm.to_numpy()
    found = [(est.diff(y[k & (arm == 0)], y[k & (arm == 1)]), name, y[k & (arm == 0)].mean()) for name, y, k in views(df)]
    hits = sum(e.p < 0.05 for e, *_ in found)
    e, name, base = min(found, key=lambda f: f[0].p)
    rows.append([str(seed), str(hits), name, f"{100 * e.est / base:+.1f}%", f"{e.p:.3f}"])
print(txt.table(rows, ["種子", "幾個 p < 0.05", "最顯著的說法", "相對變化", "p 值"]))
df, _ = world.checkout_ab(n=10_000, effect=0, seed=1)
z, _ = relabel([(y, k) for _, y, k in views(df)], 20_000, sim.rng(1))
p = two_sided(z)
one, mc = sim.rate(p[:, 0] < 0.05)
any_, mc2 = sim.rate((p < 0.05).any(axis=1))
print(f"[重發標籤 20,000 次] 只看「全部的每人單數」誤報 {100 * one:.1f}%；二十種裡至少一種顯著 {100 * any_:.0f}%（模擬誤差 ±{100 * mc2:.1f}）；平均有 {(p < 0.05).sum(axis=1).mean():.2f} 種")
