"""替持卡人找替身：先看三個人，再看背景欄位一多，完全相同的替身剩多少。"""
from common import SEEN, np, txt, world
from scipy.spatial import cKDTree

df, _ = world.card_observational(confounding="observed")
t = df.card.to_numpy() == 1
X = (df[SEEN] / df[SEEN].std()).to_numpy()
gap, j = cKDTree(X[~t]).query(X[t], k=1)
twin = df[~t].iloc[j]
show = lambda r: f"{r.orders_pre:.0f} 單／{r.tenure:.0f} 月／{r.dist:.1f} 公里／{'辦公室' if r.office else '住家'}"
rows = []
for i in (0, 1, 5, int(np.argmax(gap))):
    a, b = df[t].iloc[i], twin.iloc[i]
    rows.append([f"#{a.user:.0f}", show(a), f"#{b.user:.0f}", show(b), f"{a.orders:.0f} − {b.orders:.0f}"])
print(txt.table(rows, ["持卡人", "前期單數／年資／距離／地址", "替身", "替身的背景", "這期單數"]))
print("[完全相同的替身] 持卡人裡，找得到至少一位未持卡者、每一欄都相同的比例")
rows, cols = [], []
for c in [*SEEN, "region"]:
    cols.append(c)
    key = df[cols].astype(str).agg("|".join, axis=1)
    has = key[t].isin(set(key[~t]))
    rows.append(["＋" * (len(cols) > 1) + c, f"{key.nunique():,}", f"{100 * has.mean():.0f}%"])
print(txt.table(rows, ["比對的欄位", "幾種組合", "找得到"]))
g = np.random.default_rng(30)
print("[最像的那位有多像] 5,000 位候選人，每欄都是標準常態")
rows = []
for k in (1, 2, 5, 10, 20):
    a, b = g.normal(size=(500, k)), g.normal(size=(5000, k))
    d = cKDTree(b).query(a)[0]
    far = np.sqrt(((a[:, None, :] - b[None, :200, :]) ** 2).sum(-1)).mean()
    rows.append([k, f"{d.mean():.2f}", f"{far:.2f}", f"{100 * d.mean() / far:.0f}%"])
print(txt.table(rows, ["幾欄", "最像的人差多遠", "隨便一位差多遠", "前者占後者"]))
