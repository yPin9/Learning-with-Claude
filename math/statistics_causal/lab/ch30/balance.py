"""平衡表：處理前後，兩組差幾個標準差。最後打開看不見的那一欄。"""
from common import NAMES, SEEN, att_weights, est, np, score, txt, world
from scipy.spatial import cKDTree


def match_weights(t, X, k=5):
    """5 位最像的替身各得 1/5 票；常被選中的人票數多。"""
    X, on = X / X.std(axis=0), t == 1
    _, j = cKDTree(X[~on]).query(X[on], k=k)
    w = np.ones(len(t))
    w[~on] = np.bincount(j.ravel(), minlength=(~on).sum()) / k
    return w


for name, conf in [("圖甲：理由都有記錄", "observed"), ("圖乙：依賴程度沒記錄", "hidden")]:
    df, truth = world.card_observational(confounding=conf)
    t = df.card.to_numpy()
    ws = [None, match_weights(t, df[SEEN].to_numpy(float)), att_weights(t, score(df))]
    rows = [[NAMES[c], *[f"{est.smd(df[c], t, w) + 0:+.2f}" for w in ws]] for c in SEEN]
    rows.append(["（打開工廠）依賴程度", *[f"{est.smd(truth.hidden.need, t, w) + 0:+.2f}" for w in ws]])
    print(f"[{name}]\n" + txt.table(rows, ["兩組差幾個標準差", "原本", "配對後", "加權後"]))
