"""邀請信（隨機寄送）讓辦卡機率變多少？四種說法，外加一個會跟著模型變的數字。"""
from common import both_ways, est, np, odds, txt, with_const, world

df, truth = world.card_invite()
z, y = df.invited.to_numpy(float), df.card.to_numpy(float)
a, b = y[z == 0].mean(), y[z == 1].mean()
d = est.diff_prop(y[z == 0].sum(), (z == 0).sum(), y[z == 1].sum(), (z == 1).sum())
print(f"[隨機寄信] 沒收到 {a:.1%}、收到 {b:.1%}")
print(f"  差 {100 * d.est:.1f} 個百分點（{100 * d.lo:.1f}～{100 * d.hi:.1f}）、機率變 {b / a:.2f} 倍、勝算變 {odds(b) / odds(a):.2f} 倍、每 {1 / d.est:.1f} 封信多一張卡")
pre, back = np.log1p(df.orders_pre), df[["dist", "tenure", "office"]]
designs = [("只有邀請信", with_const(z)), ("＋四欄背景", with_const(z, pre, back)), ("＋依賴程度（工廠才有）", with_const(z, pre, back, truth.hidden.need))]
rows, g = [], np.random.default_rng(22)
for name, X in designs:
    f = est.logit(y, X)
    lo, hi = both_ways(f.b, X)
    boot = [np.subtract(*both_ways(est.logit(y, X, w=w).b, X, w=w)[::-1]) for w in g.multinomial(len(y), np.full(len(y), 1 / len(y)), 100).astype(float)]
    e = f.at(1)
    rows.append([name, f"{np.exp(e.est):.2f}（{np.exp(e.lo):.2f}～{np.exp(e.hi):.2f}）", f"{100 * (hi - lo):.1f} ± {200 * np.std(boot):.1f}", f"{hi / lo:.2f}"])
print(txt.table(rows, ["模型", "勝算比", "平均差（百分點）", "機率比"]))
print(f"  工廠裡，收到信讓每個人的對數勝算 +1.6，也就是勝算 × {np.exp(1.6):.2f}")
