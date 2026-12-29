"""分組是好的，還要不要檢定平衡？"""
import numpy as np
from common import complete, neyman, roster, sim, txt
from scipy import stats

R = 4_000
df, y0, y1 = roster()
n, tau, pre = len(y0), (y1 - y0).mean(), df.orders_pre.to_numpy(float)
cols = {"前期單數": pre, "年資": df.tenure, "距離": df.dist, "辦公室": df.office, "北半部營運區": df.region < 20}
cols = {k: np.asarray(v, float) for k, v in cols.items()}


def one(z):
    p = []
    for x in cols.values():
        gap = ((z @ x) - ((1 - z) @ x)) / (n / 2)
        p.append(2 * stats.norm.sf(np.abs(gap / neyman(z, x, x))))
    y = np.where(z == 1, y1, y0)
    s = 2 * z - 1
    yc, xc = y - y.mean(1, keepdims=True), pre - pre.mean()
    gap_x, gap_y = (s @ xc) / (n / 2), (s * yc).sum(1) / (n / 2)
    theta = ((yc @ xc) - n / 4 * gap_x * gap_y) / (xc @ xc - n / 4 * gap_x ** 2)  # 組內斜率，等於迴歸放進分組與前期單數
    res = y - theta[:, None] * xc
    part = lambda w: ((w * res ** 2).sum(1) - (w * res).sum(1) ** 2 / (n / 2)) / (n / 2 - 1) / (n / 2)  # 一組的 s²/n
    se = np.sqrt(part(z) + part(1 - z))
    return np.array([*p, gap_y, neyman(z, y0, y1), gap_y - theta * gap_x, se])


out = sim.draws(lambda g, s: complete(g, *s), one, R, n, seed=4)
p, raw, raw_se, adj, adj_se = out[:5], *out[5:]
print(f"[抽籤沒有問題，每次檢定五個開辦前的欄位] {R:,} 次")
print(txt.table([[k, f"{100 * np.mean(v < .05):.1f}%"] for k, v in zip(cols, p)] + [["至少一欄 p < 0.05", f"{100 * np.mean(p.min(0) < .05):.1f}%"]], ["欄位", "p < 0.05"]))
bad = p[0] < .05
mix, mix_se = np.where(bad, adj, raw), np.where(bad, adj_se, raw_se)
rmse = lambda e, m: np.sqrt(np.mean((e[m] - tau) ** 2))
hit = lambda e, s, m: f"{100 * np.mean(np.abs(e[m] - tau) < 1.96 * s[m]):.1f}%"
every = np.ones(R, bool)
print("[三種分析規則]")
print(txt.table([[k, f"{e[every].mean() - tau:+.3f}", f"{rmse(e, every):.3f}", hit(e, s, every), f"{rmse(e, bad):.3f}", hit(e, s, bad)]
                 for k, e, s in [("都不調整", raw, raw_se), ("檢定不平衡才調整", mix, mix_se), ("一律調整", adj, adj_se)]],
                ["規則", "偏誤", "典型誤差", "命中", "不平衡時的誤差", "不平衡時命中"]))
