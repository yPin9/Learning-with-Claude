"""「同一份分析」半年後重跑，每次只動一件小事，1.42 會變成多少。"""
import numpy as np
from pipe import est, world
from stlab import txt

COLS = ["orders_pre", "tenure", "dist", "office"]
base, _ = world.card_observational()
g = np.random.default_rng(390)


def numbers(df, seed=39, reps=300, log=False):
    df = df.reset_index(drop=True)
    C = df[COLS].astype(float)
    if log:
        C["orders_pre"] = np.log1p(C.orders_pre)
    y, X, r = df.orders.to_numpy(float), np.column_stack([df.card, np.ones(len(df)), C]), np.random.default_rng(seed)
    b = []
    for _ in range(reps):
        w = r.poisson(1, len(y))[:, None] * X
        b.append(np.linalg.solve(w.T @ X, w.T @ y)[0])
    lo, hi = np.quantile(b, [.025, .975])
    return f"{est.ols(y, X).b[0]:.4f}", f"{lo:.4f}～{hi:.4f}", f"{est.match(y, df.card, C, k=1):.4f}"


late = base.copy()
who = g.choice(len(base), 900, replace=False)
late.loc[who, "orders"] += 1
cancel = base.assign(orders=base.orders - g.binomial(base.orders, 0.04))
cases = [("半年前的報告", numbers(base)),
         ("一字不改再跑一次", numbers(base)),
         ("資料一樣，列的順序不同", numbers(base.sample(frac=1, random_state=1))),
         ("沒有固定種子", numbers(base, seed=40)),
         ("倉庫補登了 900 筆晚到的訂單", numbers(late)),
         ("2% 的人要求刪除帳號", numbers(base[g.random(len(base)) > .02])),
         ("「完成單數」改成扣掉退單", numbers(cancel)),
         ("手動刪掉 30 位看起來怪的大戶", numbers(base.drop(base.orders.nlargest(30).index))),
         ("同事覺得前期單數該取 log", numbers(base, log=True))]
print("[重跑同一份分析，每次只動一件事]")
print(txt.table([[k, *v] for k, v in cases], ["動了什麼", "迴歸", "自助區間", "配對"]))
