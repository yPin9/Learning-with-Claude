"""兩層：店往自己的區收，區往全部收。用格點把「這一區的平均」整條曲線算出來，不只取一個數。"""
import numpy as np
from scipy.special import betaln

from common import est, load, rmse, txt

LOGIT = np.linspace(-4.5, 0.5, 81)                 # 每一區平均遲到率的候選值（對數勝算）
MU = 1 / (1 + np.exp(-LOGIT))


def fit(k, n, reg):
    """試遍 行李張數 s、總平均 c、區與區的差異 t，挑資料最可能的一組。回傳 (每家的估計, 每區的平均, (s, c, t))。"""
    G, best = reg.max() + 1, (-np.inf,)
    for s in (15, 20, 25, 30, 36, 43, 52, 62, 75, 100, 150):
        a, b = s * MU, s * (1 - MU)
        one = betaln(k[:, None] + a, (n - k)[:, None] + b) - betaln(a, b)          # 每家店 × 每個候選平均
        L = np.zeros((G, len(MU)))
        np.add.at(L, reg, one)                                                    # 同一區的店相乘（log 相加）
        for t in (0.05, 0.1, 0.15, 0.2, 0.25, 0.3, 0.35, 0.4, 0.5, 0.6, 0.8):
            for c in np.arange(-2.4, -1.4, 0.05):
                lp = -0.5 * ((LOGIT - c) / t) ** 2
                w = L + lp - np.log(np.exp(lp).sum())
                top = w.max(1, keepdims=True)
                W = np.exp(w - top)
                ll = (top[:, 0] + np.log(W.sum(1))).sum()
                if ll > best[0]:
                    best = (ll, s, c, t, W / W.sum(1, keepdims=True))
    _, s, c, t, W = best
    center = W @ MU
    return (k + s * center[reg]) / (n + s), center, (s, c, t)


df, p = load()
k, n, reg = (df[c].to_numpy() for c in ("late", "orders", "region"))
two, center, (s, c, t) = fit(k, n, reg)
a, b, one = est.beta_binom(k, n)
print(f"[估出來的兩層] 區與區的標準差 {t:.2f}（真值 0.35），區內行李 {s} 張（不分區時 {a + b:.0f} 張），總平均 {1 / (1 + np.exp(-c)):.1%}")
raw = np.bincount(reg, k) / np.bincount(reg, n)
o = np.argsort(-center)
print("[最慢和最快的區] 新開的店還沒有任何一單，該猜多少？")
print(txt.table([[f"第 {r} 區", np.sum(reg == r), f"{np.bincount(reg, n)[r]:,.0f}", f"{raw[r]:.1%}", f"{center[r]:.1%}", f"{p[reg == r].mean():.1%}"] for r in (*o[:3], *o[-3:])],
                ["", "幾家店", "幾單", "直接合併", "區的平均", "真正平均"]))
print("[同樣是 3 中 2，開在不同區] 只往全部收：{:.1%}".format((2 + a) / (3 + a + b)) + "；兩層：" + "、".join(f"第 {r} 區 {(2 + s * center[r]) / (3 + s):.1%}" for r in (o[0], o[-1])))
got = []
for seed in range(20):
    d, q = load(5_000 + seed)
    kk, nn, rr = (d[c].to_numpy() for c in ("late", "orders", "region"))
    e2, e1, small = fit(kk, nn, rr)[0], est.beta_binom(kk, nn)[2], nn < 20
    mine = np.bincount(rr, kk, 40) / np.bincount(rr, nn, 40)
    got.append([rmse(v[m], q[m]) for m in (np.ones(800, bool), small) for v in (kk / nn, mine[rr], e1, e2)])
v = 100 * np.mean(got, 0)
print("[換 20 份資料] RMSE（百分點）\n" + txt.table([["全部的店", *(f"{x:.1f}" for x in v[:4])], ["不到 20 單的店", *(f"{x:.1f}" for x in v[4:])]], ["", "各看各的", "用區平均", "往全部收", "兩層"]))
print(f"  兩層比一層準的有 {sum(g[3] < g[2] for g in got)} ／ 20 份")
