"""雙重穩健：故意弄壞一半。壞的模型＝忘了放前期單數；好的結果模型＝前期單數每個值一欄（8 單以上合併）。"""
from common import SEEN, est, np, score, sim, strata, txt, with_const, world


def once(g):
    df, truth = world.card_observational(8_000, "observed", seed=int(g.integers(1 << 31)))
    y, t = df.orders.to_numpy(float), df.card.to_numpy()
    Z = with_const(*[df[c] for c in SEEN[1:]]).astype(float)
    bad_e = 1 / (1 + np.exp(-Z @ est.logit(t, Z).b))
    G = np.column_stack([est.dummies(df.orders_pre.clip(upper=8), drop=False), Z[:, 1:]])
    good_e = score(df)
    good_m, bad_m = [[M @ est.ols(y[t == d], M[t == d]).b for d in (1, 0)] for M in (G, Z)]
    out = [est.aipw(y, t, e, *m) for m in (good_m, bad_m) for e in (good_e, bad_e)]
    plain = [est.ipw(y, t, good_e).est, est.ipw(y, t, bad_e).est, (good_m[0] - good_m[1]).mean(), (bad_m[0] - bad_m[1]).mean()]
    att = [est.match(y, t, df[SEEN], k=5), strata(y, t, good_e), est.ipw(y, t, good_e, "ATT").est]
    return [v - truth["ATE"] for v in [o.est for o in out] + plain] + [v - truth["ATT"] for v in att]


R = 150
r = sim.repeat(once, R, seed=301)
f = lambda j: f"{r[:, j].mean():+.2f}（{r[:, j].std(ddof=1):.2f}）"
print(f"[{R} 份資料，每份 8,000 人] 平均偏誤（每次的晃動）；平均的模擬誤差約 {r[:, 0].std(ddof=1) / np.sqrt(R):.3f}")
print(txt.table([["雙重穩健", f(0), f(1), f(2), f(3)], ["只用傾向分數", f(4), f(5), f(4), f(5)], ["只用結果模型", f(6), f(6), f(7), f(7)]],
                ["", "兩個都對", "傾向分數壞", "結果模型壞", "兩個都壞"]))
print("[對持卡人的三種做法，傾向分數是對的]")
print(txt.table([[n, f"{r[:, j].mean():+.2f}", f"{r[:, j].std(ddof=1):.2f}"] for n, j in (("配對，5 位最像的", 8), ("分成 20 層", 9), ("加權", 10))], ["", "平均偏誤", "每次的晃動"]))
