"""四種用替身的方法，兩份資料：辦卡的理由都有記錄（圖甲）、有一個理由沒記錄（圖乙）。"""
from common import est, np, outcome, score, strata, txt, with_const, world, SEEN

cols, cells = [], []
for conf in ("observed", "hidden"):
    df, truth = world.card_observational(confounding=conf)
    y, t, e = df.orders.to_numpy(float), df.card.to_numpy(), score(df)
    f = lambda q: f"{q.est:+.2f}（{q.lo:.2f}～{q.hi:.2f}）"
    cells.append([f(est.diff(y[t == 0], y[t == 1])), f(est.ols(y, with_const(t, *[df[c] for c in SEEN])).at(1)),
                  f"{est.match(y, t, df[SEEN], k=5):+.2f}", f"{strata(y, t, e):+.2f}", f(est.ipw(y, t, e, "ATT")), f"{truth['ATT']:+.2f}",
                  f(est.ipw(y, t, e)), f(est.aipw(y, t, e, outcome(df, 1), outcome(df, 0))), f"{truth['ATE']:+.2f}"])
names = ["直接相減", "直線迴歸（Ch 20 的加權）", "對持卡人：配對，5 位最像的", "對持卡人：分成 20 層", "對持卡人：加權", "  真值 ATT", "對所有人：加權", "對所有人：雙重穩健", "  真值 ATE"]
print(txt.table([[n, a, b] for n, a, b in zip(names, *cells)], ["做法", "圖甲：理由都有記錄", "圖乙：依賴程度沒記錄"]))
