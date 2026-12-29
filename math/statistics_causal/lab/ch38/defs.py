"""同一份實驗資料、同一個名字「結帳成功率」，五份 notebook 的五種寫法。"""
from xp import est, txt, world

df, _ = world.checkout_ab()


def total(d):
    a, b = d[d.arm == 0], d[d.arm == 1]
    return a.orders.sum() / a.sessions.sum(), est.diff_ratio(a.orders, a.sessions, b.orders, b.sessions)


def person(d, y):
    a, b = y[d.arm == 0], y[d.arm == 1]
    return a.mean(), est.diff(a, b)


rows = [("每次結帳：Σ成功 ÷ Σ造訪", *total(df)),
        ("每個人先算自己的比率，再平均", *person(df, df.orders / df.sessions)),
        ("至少成功一次的人占幾成", *person(df, df.orders > 0)),
        ("同第一種，join 前期資料時掉了新用戶", *total(df[df.new_user == 0])),
        ("同第一種，只算第一週進來的人", *total(df[df.day < 7]))]
print("[同一個實驗，都叫「結帳成功率」]")
print(txt.table([[n, f"{100 * base:.1f}%", f"{100 * e.est:+.2f}", f"{100 * e.lo:+.2f}～{100 * e.hi:+.2f}", f"{e.p:.1g}"] for n, base, e in rows],
                ["寫法", "舊版", "差幾個百分點", "95% 區間", "p"]))
