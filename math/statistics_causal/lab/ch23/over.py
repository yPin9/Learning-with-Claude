"""聚得太粗：每個人各自抽籤，效果各區不同。以區聚類會怎樣，看你想推論到哪裡。"""
from common import np, stats, txt

G, m, reps, g = 40, 500, 4000, np.random.default_rng(23)
rows = []
fixed = 0.3 + 0.25 * g.normal(size=G)
for name, redraw in (("就是這 40 區", False), ("以後的新城市（每次換 40 區）", True)):
    tau = 0.3 + 0.25 * g.normal(size=(reps, G)) if redraw else np.broadcast_to(fixed, (reps, G))
    target = 0.3 if redraw else fixed.mean()
    level = 0.4 * g.normal(size=(reps, G)) if redraw else 0.4 * g.normal(size=G)
    # 每區兩組各 m/2 人，個人雜訊標準差 1；分別產生各組平均
    a, b = level + np.sqrt(2 / m) * g.normal(size=(reps, G)), level + tau + np.sqrt(2 / m) * g.normal(size=(reps, G))
    gap, hat = b - a, (b - a).mean(1)
    hc = np.sqrt(4 / (G * m) * (1 + np.var(np.concatenate([a, b], 1), axis=1)))          # 個人層級：雜訊＋各區高低
    cl = np.sqrt(((gap - hat[:, None]) ** 2).sum(1) / G ** 2 * G / (G - 1))
    hit = lambda se, q: np.mean(np.abs(hat - target) <= q * se)
    rows.append([name, f"{hat.std():.4f}", f"{hc.mean():.4f}（{hit(hc, 1.96):.0%}）", f"{cl.mean():.4f}（{hit(cl, stats.t.ppf(0.975, G - 1)):.0%}）"])
print(txt.table(rows, ["想推論到哪裡（各 4,000 次）", "真正的晃動", "一人一票（命中率）", "以區聚類（命中率）"]))
