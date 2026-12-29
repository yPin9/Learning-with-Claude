"""群數太少。每一群一個平均數，處理沒有效果，四種檢定的誤報率。"""
from common import cluster_t, halves, np, stats, txt


def rates(on, off, reps, seed, B=399):
    g, G = np.random.default_rng(seed), on + off
    y, z = g.normal(size=(reps, G)), halves(g, reps, G, on)
    t = np.abs(cluster_t(y, z))
    u = y - y.mean(1, keepdims=True)                              # 先假設沒有效果
    flips = g.choice([-1.0, 1.0], (B, reps, G))
    with np.errstate(divide="ignore", invalid="ignore"):
        wild = (np.nan_to_num(np.abs(cluster_t(flips * u, z)), nan=0, posinf=1e9) >= t - 1e-9).mean(0)
        perm = np.mean([np.abs(cluster_t(y, halves(g, reps, G, on))) >= t - 1e-9 for _ in range(B)], axis=0)
    return [np.mean(t > 1.96), np.mean(t > stats.t.ppf(0.975, G - 1)), np.mean(wild < 0.05), np.mean((perm * B + 1) / (B + 1) <= 0.05)]


rows = []
for on, off in ((20, 20), (10, 10), (6, 6), (4, 4), (3, 3), (4, 36), (2, 38), (2, 6)):
    r = rates(on, off, 2500, on * 100 + off)
    rows.append([f"{on} 對 {off}", f"{on + off}", *(f"{v:.1%}" for v in r)])
print("[完全沒有效果，各 2,500 次] p < 0.05 的比例，應該是 5%")
print(txt.table(rows, ["處理對對照", "群數", "聚類＋1.96", "聚類＋t(G−1)", "wild 自助法", "重抽籤"]))
