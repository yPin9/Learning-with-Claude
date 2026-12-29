"""六萬人、40 區。籤抽在不同的層級，誤報率差多少？結果用真的單數，處理是假的。"""
from common import np, stats, txt, world

df, _ = world.card_observational()
y, r = df.orders.to_numpy(float), df.region.to_numpy()
n, m = len(y), np.bincount(r)
mean = np.bincount(r, y) / m
within = ((y - mean[r]) ** 2).sum() / (n - 40)
between = ((m * (mean - y.mean()) ** 2).sum() / 39 - within) / m.mean()
rho = between / (between + within)
print(f"[組內相關] 每人單數：區與區之間的變異 {between:.3f}、區內 {within:.3f} → ρ ＝ {rho:.4f}；平均每區 {m.mean():,.0f} 人")
g, rows, crit = np.random.default_rng(23), [], stats.t.ppf(0.975, 39)
for name, lo, hi, reps in (("每個人各自抽", 0.5, 0.5, 1000), ("各區比例不同（三成或七成）", 0.3, 0.7, 1000), ("整區一起抽", 0.0, 1.0, 1000)):
    out = []
    for _ in range(reps):
        p = np.where(np.argsort(g.random(40)) < 20, lo, hi)[r]
        d = (g.random(n) < p).astype(float)
        dt = d - d.mean()
        S = dt @ dt
        b = dt @ y / S
        s = dt * (y - y.mean() - b * dt)
        c = np.bincount(r, s)
        out.append([b, np.sqrt(s @ s) / S, np.sqrt(c @ c * 40 / 39) / S])
    b, hc, cl = np.array(out).T
    same = ((hi - lo) / 2) ** 2 / 0.25
    rows.append([name, f"{same:.2f}", f"{1 + (m.mean() - 1) * rho * same:.1f}", f"{(b.std() / hc.mean()) ** 2:.1f}", f"{np.mean(np.abs(b / hc) > 1.96):.0%}", f"{np.mean(np.abs(b / cl) > crit):.0%}"])
print(txt.table(rows, ["誰抽籤（各 1,000 次）", "處理的組內相關", "設計效應：公式", "模擬", "誤報：一人一票", "以區聚類"]))
