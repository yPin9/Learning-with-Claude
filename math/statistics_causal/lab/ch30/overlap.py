"""重疊：兩群人的傾向分數分布、最大的權重，以及修剪之後估的是誰。"""
from common import est, np, outcome, score, txt, world

df, truth = world.card_observational(confounding="observed")
y, t, e = df.orders.to_numpy(float), df.card.to_numpy(), score(df)
gain = (truth.hidden.y1 - truth.hidden.y0).to_numpy()
edges = np.array([0, .03, .05, .1, .2, .3, .5, .7, 1])
h1, h0 = np.histogram(e[t == 1], edges)[0], np.histogram(e[t == 0], edges)[0]
bar = lambda c: "█" * int(round(26 * c))
print("[傾向分數落在哪裡] 各組占自己那一組的比例")
print(txt.table([[f"{100 * a:.0f}%–{100 * b:.0f}%", f"{p:,}", f"{q:,}", txt.pad(bar(q / h0.sum()), 14), txt.pad(bar(p / h1.sum()), 10)] for a, b, p, q in zip(edges, edges[1:], h1, h0)],
                ["傾向分數", "有卡", "沒有卡", "沒有卡的分布", "有卡的分布"]))
w = 1 / e[t == 1]
print(f"  對所有人加權時，有卡的 {len(w):,} 人裡，最重的一位代表 {w.max():.0f} 人，最輕的代表 {w.min():.1f} 人；有效人數 {w.sum() ** 2 / (w @ w):,.0f}")
m1, m0 = outcome(df, 1), outcome(df, 0)
rows = []
for lo in (0, 0.03, 0.05, 0.1):
    k = (e > lo) & (e < 1 - lo)
    q = est.aipw(y[k], t[k], e[k], m1[k], m0[k])
    rows.append([f"{100 * lo:.0f}%" if lo else "不修剪", f"{k.sum():,}", f"{q.est:+.2f}（{q.lo:.2f}～{q.hi:.2f}）", f"{gain[k].mean():.2f}"])
print(txt.table(rows, ["丟掉 e 低於", "剩幾人", "雙重穩健", "剩下這些人的真值"]))
