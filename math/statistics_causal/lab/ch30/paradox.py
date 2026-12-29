"""King 與 Nielsen 的批評：本來就平衡的資料，照傾向分數一直丟，背景會越來越不像。"""
from common import est, np, sim, txt, with_const
from scipy.optimize import linear_sum_assignment

N, KEEP = 100, (100, 80, 60, 40, 20, 10)


def once(g):
    X = np.r_[g.uniform(0, 5, (N, 2)), g.uniform(1, 6, (N, 2))]  # 前半沒處理、後半有處理；重疊的那塊像隨機實驗
    t = np.repeat([0, 1], N)
    Z = with_const(*X.T)
    s = Z @ est.logit(t, Z).b
    byscore = np.abs(s[N:, None] - s[None, :N])
    L = np.linalg.cholesky(np.linalg.inv(np.cov(X.T)))           # 馬氏距離：先把兩欄的單位與相關消掉
    A = X @ L
    byback = np.sqrt(((A[N:, None] - A[None, :N]) ** 2).sum(-1))
    out = []
    for cost in (byscore, byback):
        i, j = linear_sum_assignment(cost)                       # 一對一配，總距離最小
        far = np.sqrt(((A[N + i] - A[j]) ** 2).sum(1))           # 每一對的背景實際差多遠
        o = np.argsort(cost[i, j])                               # 從最像的留起，丟掉最不像的
        for k in KEEP:
            q = o[:k]
            out += [far[q].mean(), ((X[N + i[q]].mean(0) - X[j[q]].mean(0)) ** 2).sum()]
    return out


R = 400
r = sim.repeat(once, R, seed=302).mean(0).reshape(2, len(KEEP), 2)
print(f"[{R} 份資料，兩組各 {N} 人] 一對一配對，再從最不像的開始丟")
print(txt.table([[k, *[f"{r[m, a, b]:.2f}" for m in (0, 1) for b in (0, 1)]] for a, k in enumerate(KEEP)],
                ["留下幾對", "照傾向分數：每對差多遠", "平均差的平方", "照背景：每對差多遠", "平均差的平方"]))
