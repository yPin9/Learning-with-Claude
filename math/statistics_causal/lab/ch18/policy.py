"""邀請信該寄給誰：照效果排，和照利潤排。"""
import numpy as np
from common import est, txt, world

df, _ = world.card_invite()
FEE, SHIP, MARGIN = world.CARD_FEE, world.SHIP_FEE, world.MARGIN
df["money"] = MARGIN * df.orders + df.card * (FEE - SHIP * df.orders)  # 這個人四週替公司留下多少
edges, names = [0, 1, 2, 4, 7], ["0 單", "1 單", "2–3 單", "4–6 單", "7 單以上"]
df["seg"] = np.searchsorted(edges, df.orders_pre, "right") - 1
half = np.random.default_rng(7).random(len(df)) < .5


def effect(d, col):
    return est.diff(d[col][d.invited == 0], d[col][d.invited == 1])


learn, test = df[half], df[~half]
rows, keep, big = [], [], []
for s, name in enumerate(names):
    d = learn[learn.seg == s]
    o, m = effect(d, "orders"), effect(d, "money")
    keep.append(m.est > 0)
    big.append(o.est)
    rows.append([name, f"{100 * np.mean(learn.seg == s):.0f}%", f"{100 * effect(d, 'card').est:+.0f}pp", f"{o.est:+.2f}（{o.lo:+.2f}～{o.hi:+.2f}）", f"{m.est:+.1f}（{m.lo:+.1f}～{m.hi:+.1f}）"])
print("[前半的人：寄信對每個人的平均影響]")
print(txt.table(rows, ["前期單數", "占比", "辦卡率", "單數", "NT$"]))
rank = np.argsort(big)[::-1]
rules = {"全部都寄": [True] * 5, "寄給單數效果最大的兩群": [s in rank[:2] for s in range(5)], "寄給前半算出會賺的群": keep, "都不寄": [False] * 5}
share = np.array([np.mean(test.seg == s) for s in range(5)])
v = [effect(test[test.seg == s], "money") for s in range(5)]
mean, var = share * [x.est for x in v], (share * [x.se for x in v]) ** 2  # 每一群的貢獻 ＝ 占比 × 那一群的效果
rows = []
for k, r in rules.items():
    r = np.array(r)
    t, h = mean[r].sum(), 1.96 * np.sqrt(var[r].sum())
    rows.append([k, f"{100 * share[r].sum():.0f}%", f"{t:+.2f}（{t - h:+.2f}～{t + h:+.2f}）" if r.any() else "0"])
print("[後半的人：照這條規則寄，平均每位使用者每四週多賺多少]")
print(txt.table(rows, ["規則", "寄給幾成", "NT$"]))
