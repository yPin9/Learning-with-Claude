"""經驗貝氏：行李由八百家店自己決定。--wrong 估組間變異時忘了扣掉抽樣雜訊。"""
import sys

import numpy as np

from common import est, load, rmse, spread, txt, worst

wrong = "--wrong" in sys.argv
df, p = load()
k, n = df.late.to_numpy(), df.orders.to_numpy()
m, B, s = spread(k, n, forget=wrong)
a, b, post = est.beta_binom(k, n)
mine = (k + s * m) / (n + s)
print(f"[自己算] 平均 {m:.1%}，店與店的標準差 {np.sqrt(B):.1%}，行李 {s:.1f} 張｜est.beta_binom：Beta({a:.1f}, {b:.1f})，平均 {a / (a + b):.1%}，行李 {a + b:.1f} 張")
print(f"  真正的標準差 {p.std():.1%}")
ok = abs(s / (a + b) - 1) < 0.25 and np.abs(mine - post).max() < 0.02
print(f"  兩種算法每一家最多差 {100 * np.abs(mine - post).max():.1f} 個百分點　{'ok' if ok else '不合'}")
if wrong:
    sys.exit(not ok)

x, pool = k / n, np.full(len(n), k.sum() / n.sum())
print("[幾家店] 報表 → 收縮之後")
show = [int(np.flatnonzero((n == 3) & (k == 2))[0]), int(np.argmin(np.where(k == 0, n, 10 ** 6))), int(np.argmax(np.where(n >= 40, x, 0))), int(np.argmax(np.where(n >= 300, x, 0)))]
print(txt.table([[f"#{i}", f"{n[i]} 中 {k[i]}", f"{x[i]:.1%}", f"{n[i] / (n[i] + a + b):.0%}", f"{post[i]:.1%}", f"{p[i]:.1%}"] for i in show],
                ["店", "資料", "報表", "信自己幾成", "收縮後", "真值"]))

got = []
for seed in range(200):
    d, q = load(1_000 + seed)
    kk, nn = d.late.to_numpy(), d.orders.to_numpy()
    _, _, e = est.beta_binom(kk, nn)
    raw, bad = kk / nn, set(worst(q).tolist())
    hit = lambda v: len(bad & set(worst(v).tolist()))
    got.append([rmse(raw, q), rmse(np.full(800, kk.sum() / nn.sum()), q), rmse(e, q), hit(raw), hit(np.where(nn >= 50, raw, 0)), hit(e), nn[worst(raw)].mean(), nn[worst(e)].mean()])
v = np.mean(got, 0)
one = [rmse(x, p), rmse(pool, p), rmse(post, p)]
hit = lambda z: len(set(worst(p).tolist()) & set(worst(z).tolist()))
print("[三種做法] 誤差是 RMSE（百分點）")
print(txt.table([["各看各的", f"{100 * one[0]:.1f}", f"{hit(x)}", f"{100 * v[0]:.1f}", f"{v[3]:.1f}"], ["全部合併", f"{100 * one[1]:.1f}", "—", f"{100 * v[1]:.1f}", "—"],
                 ["滿 50 單才排", "—", f"{hit(np.where(n >= 50, x, 0))}", "—", f"{v[4]:.1f}"], ["收縮", f"{100 * one[2]:.1f}", f"{hit(post)}", f"{100 * v[2]:.1f}", f"{v[5]:.1f}"]],
                ["做法", "這份資料誤差", "抓對幾家", "200 份的誤差", "200 份平均抓對"]))
print(f"  收縮比較準的有 {np.mean([g[2] < g[0] for g in got]):.0%} 份｜榜上十家的平均單數：報表 {v[6]:.0f}、收縮 {v[7]:.0f}、全體 {n.mean():.0f}")
