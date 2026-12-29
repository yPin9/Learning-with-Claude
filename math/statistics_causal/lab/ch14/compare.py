"""一頁結帳：扣之前、扣之後，再和迴歸對答案。"""
import numpy as np
from common import est, leftover, mine, txt, world

df, truth = world.checkout_ab()
arm, items = df.arm.to_numpy(), []
for y, x, name in (("orders", "orders_pre", "每人單數"), ("spend", "spend_pre", "每人金額")):
    a = est.diff(df[y][arm == 0], df[y][arm == 1])
    gap, se, theta, cut = mine(df[y], df[x], arm)
    t = truth["orders_per_user" if y == "orders" else "spend_per_user"]
    print(f"[{name}] 真值 {t:+.3f}")
    print(txt.table([["直接比", f"{a.est:+.3f}", f"{a.se:.4f}", f"{a.lo:+.3f}～{a.hi:+.3f}"],
                     ["CUPED", f"{gap:+.3f}", f"{se:.4f}", f"{gap - 1.96 * se:+.3f}～{gap + 1.96 * se:+.3f}"]], ["做法", "估計", "標準誤", "95% 區間"]))
    print(f"  變異少 {100 * cut:.0f}%，等於樣本變成 {1 / (1 - cut):.2f} 倍")
sd, lean = df.orders.std(), leftover(df.orders, [df.orders_pre]).std()
print("[換成人數] 每人單數，想看出 +0.044，檢定力 80%")
print(txt.table([[k, f"{est.n_per_arm(0.044, v):,}", f"{100 * est.power(0.044, 20_000, v):.0f}%"] for k, v in (("直接比", sd), ("CUPED", lean))],
                ["做法", "每組要幾人", "每組 2 萬人的檢定力"]))
y, x, one = df.orders.to_numpy(float), df.orders_pre.to_numpy(float), np.ones(len(df))
gap, se, theta, _ = mine(y, x, arm)
lib, _ = est.cuped(y, x, arm)
o = est.ols(y, np.column_stack([arm, one, x]))
xc = x - x.mean()
l = est.ols(y, np.column_stack([arm, one, xc, arm * xc]))
print("[對答案] 每人單數")
print(txt.table([["十行版", f"{gap:.5f}", f"{se:.5f}"], ["est.cuped", f"{lib.est:.5f}", f"{lib.se:.5f}"],
                 ["迴歸：分組＋前期單數", f"{o.b[0]:.5f}", f"{o.se[0]:.5f}"], ["迴歸：再加兩者相乘（Lin）", f"{l.b[0]:.5f}", f"{l.se[0]:.5f}"]], ["做法", "估計", "標準誤"]))
print("[多放幾欄] 每人單數的變異少多少")
bins = np.minimum(df.orders_pre, 12).to_numpy()
sets = [("前期單數", [x]), ("前期單數，切成 13 格（事後分層）", list((bins[:, None] == np.arange(1, 13)).T.astype(float))),
        ("前期單數＋log", [x, np.log1p(x)]), ("＋前期造訪、前期金額", [x, np.log1p(x), df.sessions_pre, df.spend_pre]),
        ("＋舊手機、新用戶", [x, np.log1p(x), df.sessions_pre, df.spend_pre, df.old_phone, df.new_user])]
print(txt.table([[k, f"{100 * (1 - leftover(y, c).var() / y.var()):.1f}%"] for k, c in sets], ["用什麼預測", "變異縮減"]))
