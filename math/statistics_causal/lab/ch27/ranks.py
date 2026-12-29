"""名次也有區間：從每家的後驗各抽一個遲到率，排一次名，重複很多次。"""
import numpy as np

from common import est, load, sim, txt, worst


def shuffle(k, n, reps, g):
    """回傳 (reps, 店數) 的名次，1 是最差。"""
    a, b, _ = est.beta_binom(k, n)
    draw = g.beta(a + k, b + n - k, (reps, len(k)))
    return np.argsort(np.argsort(-draw, axis=1), axis=1) + 1, draw


df, p = load()
k, n = df.late.to_numpy(), df.orders.to_numpy()
r, draw = shuffle(k, n, 4_000, sim.rng(3))
real = np.argsort(np.argsort(-p)) + 1
_, _, post = est.beta_binom(k, n)
print("[收縮後最差的十家] 名次的 90% 範圍，和「真的在最差十家裡」的機率")
print(txt.table([[f"#{i}", f"{n[i]} 中 {k[i]}", f"{post[i]:.0%}", "{:.0f}～{:.0f}".format(*np.quantile(r[:, i], [0.05, 0.95])), f"{np.mean(r[:, i] <= 10):.0%}", f"{np.mean(r[:, i] <= 80):.0%}", real[i]]
                 for i in worst(post)], ["店", "資料", "收縮後", "名次範圍", "在最差 10", "在最差 80", "真正名次"]))
mid = int(np.argsort(np.abs(np.median(r, 0) - 400))[0])
print(f"  中段的店，例如 #{mid}（{n[mid]} 中 {k[mid]}）：名次範圍 {np.quantile(r[:, mid], .05):.0f}～{np.quantile(r[:, mid], .95):.0f}")
print("[超過 20% 的店有幾家]")
print(f"  報表 {np.sum(k / n > .2)}　收縮後的估計 {np.sum(post > .2)}　把每家的機率加起來 {np.mean(draw > .2, 0).sum():.0f}　真正 {np.sum(p > .2)}")
said, true, count = [], [], []
for s in range(60):
    d, q = load(3_000 + s)
    kk, nn = d.late.to_numpy(), d.orders.to_numpy()
    rr, dd = shuffle(kk, nn, 400, sim.rng(s))
    said.append(np.mean(rr <= 80, 0))
    true.append(np.argsort(np.argsort(-q)) < 80)
    count.append([np.sum(kk / nn > .2), np.sum(est.beta_binom(kk, nn)[2] > .2), np.mean(dd > .2, 0).sum(), np.sum(q > .2)])
said, true = np.concatenate(said), np.concatenate(true)
rows = [[f"{lo:.0%}～{hi:.0%}", f"{m.sum():,}", f"{said[m].mean():.0%}", f"{true[m].mean():.0%}"] for lo, hi in ((0, .05), (.05, .2), (.2, .4), (.4, .6), (.6, .8), (.8, 1.01)) for m in [(said >= lo) & (said < hi)]]
rows[-1][0] = "80%～100%"
print("[換 60 份資料] 說「在最差 80 家裡的機率」是多少，實際上有幾成\n" + txt.table(rows, ["說的機率", "幾家次", "平均說", "實際"]))
print("  超過 20% 的家數，60 份平均：報表 {:.0f}、收縮後的估計 {:.0f}、機率加總 {:.0f}、真正 {:.0f}".format(*np.mean(count, 0)))
