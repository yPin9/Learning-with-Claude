"""岔路：每次都只做一次檢定，但做哪一次是看了資料才決定的。新版什麼都沒改。"""
import numpy as np

from common import groups, relabel, sim, txt, two_sided, world

R = 4_000
df, _ = world.checkout_ab(n=10_000, effect=0, seed=2)
orders, spend = df.orders.to_numpy(float), df.spend.to_numpy(float)
cap = np.minimum(spend, np.quantile(spend, 0.99))
G = {k: np.asarray(v) for k, v in groups(df).items()}
seg = ["新用戶", "老用戶", "舊手機", "新手機"]
cols = [(spend, G["全部"]), (cap, G["全部"])] + [(spend, G[s]) for s in seg] + [(orders, G["全部"])]
z, d = relabel(cols, R, sim.rng(6))
p = two_sided(z)
pick = lambda c: p[np.arange(R), c]  # noqa: E731
a = p[:, 0]
b = pick(np.where(np.abs(d[:, 1]) > np.abs(d[:, 0]), 1, 0))              # 哪個版本的差距比較大就用哪個
c = pick(2 + np.argmax(np.abs(d[:, 2:6]), axis=1))                       # 看圖，挑差最多的那一群來檢定
e = np.where(a < 0.05, a, c)                                             # 整體沒過，才去看差最多的那一群
f = np.where(np.minimum(a, p[:, 6]) < 0.05, np.minimum(a, p[:, 6]), np.minimum(b, c))
print(f"新版什麼都沒改，標籤重發 {R:,} 次；最後寫進報告的 p 值小於 0.05 的比例（模擬誤差 ±0.3～0.6）")
print(txt.table([[n, f"{100 * (v < 0.05).mean():.1f}%"] for n, v in (("事前寫好：全部的每人金額", a), ("看哪個差距大，決定要不要封頂在 P99", b), ("看圖，只檢定差最多的那一群", c),
                                                                    ("整體沒過，再檢定差最多的那一群", e), ("金額沒過看單數，再沒過試封頂或分群", f))], ["怎麼決定做哪一個檢定", "誤報"]))
