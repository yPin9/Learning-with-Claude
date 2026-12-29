"""聚類三明治：先在群裡加起來，再平方。--wrong 先平方再加（忘了分群），應該變紅。"""
import statsmodels.api as sm

from common import est, np, quiet, sys

print("[四列、兩區] 每一列的 d̃·u")
for name, s in (("同區同方向", [[1, 1], [-1, -1]]), ("同區互相抵銷", [[1, -1], [1, -1]])):
    s = np.array(s, float)
    print(f"  {name}：{s.astype(int).tolist()}  先平方再加 {(s ** 2).sum():.0f}，先加再平方 {(s.sum(1) ** 2).sum():.0f}")
Y = quiet()
G, T = Y.shape
region, week = np.repeat(np.arange(G), T), np.tile(np.arange(T), G)
z = np.random.default_rng(77).permutation(np.r_[np.ones(20), np.zeros(20)])
d = z[region] * (week >= T // 2)
X = np.column_stack([d, est.dummies(region, drop=False), est.dummies(week)])
y = Y.ravel()
bread = np.linalg.inv(X.T @ X)
b = bread @ (X.T @ y)
score = X * (y - X @ b)[:, None]                                   # 每一列對每個係數的 x·u
who = np.arange(len(y)) if "--wrong" in sys.argv else region
s = np.stack([np.bincount(who, c) for c in score.T], axis=1)       # 先在同一群裡加起來
k, n, g = X.shape[1], len(y), who.max() + 1
V = bread @ (s.T @ s) @ bread * g / (g - 1) * (n - 1) / (n - k)
mine, lib = np.sqrt(V[0, 0]), est.ols(y, X, groups=region)
ref = sm.OLS(y, X).fit(cov_type="cluster", cov_kwds=dict(groups=region))
ok = np.allclose([mine, lib.se[0]], ref.bse[0], atol=1e-6)
print(f"[一個假政策，2,400 列、{k} 欄] 估計 {b[0]:+.2f}")
print(f"  傳統 {est.ols(y, X, 'iid').se[0]:.4f}、HC1 {est.ols(y, X).se[0]:.4f}；聚類：自己寫 {mine:.4f}、est.ols {lib.se[0]:.4f}、statsmodels {ref.bse[0]:.4f}  {'ok' if ok else '不符'}")
for name, f in (("傳統", est.ols(y, X, "iid")), ("以區聚類", lib)):
    print(f"  {name}：{f.at(0)}")
sys.exit(not ok)
