"""校準：說 30% 的那群人，是不是真的有三成辦卡？再加一個只留十分之一沒辦卡的人的實驗。"""
from common import card_model, est, np, prob, txt, with_const, world

df, _ = world.card_observational()
y, X = card_model(df)
half = np.random.default_rng(22).random(len(y)) < 0.5  # 一半拿來估，另一半拿來對
line = with_const(df.orders_pre, df.dist, df.tenure, df.office)
p1, p2 = prob(line @ est.logit(y[half], line[half]).b), prob(X @ est.logit(y[half], X[half]).b)
rows = []
for lo, hi in ((0, 0.03), (0.03, 0.06), (0.06, 0.1), (0.1, 0.2), (0.2, 0.4), (0.4, 0.7), (0.7, 1)):
    row = [f"{lo:.0%}–{hi:.0%}"]
    for p in (p1, p2):
        m = ~half & (p >= lo) & (p < hi)
        row += [f"{m.sum():,}", f"{p[m].mean():.1%}" if m.sum() else "—", f"{y[m].mean():.1%}" if m.sum() else "—"]
    rows.append(row)
print("[沒有用來估的那一半] 左：前期單數直接放；右：放 log(1＋前期單數)")
print(txt.table(rows, ["預測機率", "人數", "預測", "實際", "人數", "預測", "實際"]))
for name, p in (("直接放", p1), ("取對數", p2)):
    q = p[~half]
    print(f"  {name}：平均對數概似 {np.mean(np.log(np.where(y[~half] == 1, q, 1 - q))):.4f}")
f, g = est.logit(y, X), np.random.default_rng(3)
fake = (g.random(len(y)) < prob(X @ f.b)).astype(float)  # 讓模型的形狀剛好是對的
for name, v in (("真的持卡紀錄", y), ("改由模型自己產生", fake)):
    keep = (v == 1) | (g.random(len(v)) < 0.1)
    a, s = est.logit(v, X), est.logit(v[keep], X[keep])
    print(f"[沒卡的只留一成：{name}] {keep.sum():,} 列，持卡率 {v[keep].mean():.0%}")
    print(f"  前期單數係數 {a.b[1]:.3f} → {s.b[1]:.3f}（標準誤 {a.se[1]:.3f} → {s.se[1]:.3f}）、截距 {a.b[0]:.2f} → {s.b[0]:.2f}，差 {s.b[0] - a.b[0]:.2f}（log 10 ＝ {np.log(10):.2f}）")
