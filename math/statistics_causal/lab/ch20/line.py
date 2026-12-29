"""一個 X：斜率＝Cov/Var，也等於所有兩兩連線斜率的加權平均。"""
from itertools import combinations

from common import np, txt, est, solve, with_const, world

df, _ = world.card_observational()
five = df[df.user.isin([0, 1, 17, 37, 2694])]
x, y = five.orders_pre.to_numpy(float), five.orders.to_numpy(float)
b = np.cov(x, y)[0, 1] / x.var(ddof=1)
a = y.mean() - b * x.mean()
print("[五個人] 前四週單數 x，這四週單數 y")
print(txt.table([[f"#{u}", f"{p:.0f}", f"{q:.0f}", f"{a + b * p:.2f}", f"{q - a - b * p:+.2f}"] for u, p, q in zip(five.user, x, y)],
                ["使用者", "x", "y", "線上的值", "殘差"]))
print(f"  斜率 Cov/Var ＝ {b:.3f}，截距 ＝ {a:.3f}；殘差加總 {abs((y - a - b * x).sum()):.3f}、殘差乘 x 加總 {abs(((y - a - b * x) * x).sum()):.3f}")
w, s = zip(*[((x[i] - x[j]) ** 2, (y[i] - y[j]) / (x[i] - x[j])) for i, j in combinations(range(5), 2) if x[i] != x[j]])
print(f"  兩兩連線 {len(w)} 條，斜率 {min(s):+.2f}～{max(s):+.2f}；用 (x 的差)² 加權平均 ＝ {np.average(s, weights=w):.3f}")
print(f"  權重：x 差 4 單的一對占 {16 / sum(w):.0%}，差 1 單的一對占 {1 / sum(w):.0%}")

X, Y = df.orders_pre.to_numpy(float), df.orders.to_numpy(float)
print(f"[六萬人] 斜率 {np.cov(X, Y)[0, 1] / X.var(ddof=1):.3f}，解方程式 {solve(Y, with_const(X))[1]:.3f}")
d = df.card.to_numpy(float)
print(f"[x 換成有沒有卡] 斜率 {solve(Y, with_const(d))[1]:.3f}，兩組平均相減 {est.diff(Y[d == 0], Y[d == 1]).est:.3f}")
