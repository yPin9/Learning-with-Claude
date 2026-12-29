"""三種標準誤的命中率。母體是六萬人，要命中的是「六萬人算出來的係數」，不是卡的真正效果。"""
from common import SEEN, est, leftover, np, sim, txt, with_const, world
from scipy import stats

df, _ = world.card_observational()
y, d, Z = df.orders.to_numpy(float), df.card.to_numpy(float), with_const(df[SEEN])
X = np.column_stack([d, Z])
f, dt = est.ols(y, X), leftover(d, Z)
u2 = f.resid ** 2
print(f"[殘差平方的平均] 未持卡 {u2[d == 0].mean():.2f}、持卡 {u2[d == 1].mean():.2f}")
plain, robust = np.sqrt(u2.sum() / (len(y) - 6) / (dt @ dt)), np.sqrt((dt ** 2 @ u2)) / (dt @ dt)
print(f"[六萬人] 傳統 √(σ²/Σd̃²) ＝ {plain:.4f}（est {est.ols(y, X, 'iid').se[0]:.4f}）；穩健 √(Σd̃²u²)/Σd̃² ＝ {robust:.4f}（est {f.se[0]:.4f}）")


def once(n):
    def run(g):
        i = g.integers(0, len(y), n)
        A, v = X[i], y[i]
        B = np.linalg.inv(A.T @ A)
        b = B @ (A.T @ v)
        u, a, h = v - A @ b, A @ B[0], np.einsum("ij,jk,ik->i", A, B, A)
        k = A.shape[1]
        se = np.sqrt([B[0, 0] * (u @ u) / (n - k), (a * a) @ (u * u) * n / (n - k), (a * a) @ (u / (1 - h)) ** 2])
        return [b[0], *se]
    return run


rows = []
for n in (100, 500, 2000):
    r = sim.repeat(once(n), 3000, seed=n)
    hit = np.abs(r[:, :1] - f.b[0]) <= stats.t.ppf(0.975, n - 6) * r[:, 1:]
    rows.append([f"{n:,}", f"{r[:, 0].std():.3f}", *(f"{m:.3f}（{h:.1%}）" for m, h in zip(r[:, 1:].mean(0), hit.mean(0)))])
print("[每次抽 n 人，各 3,000 次] 平均標準誤（95% 區間命中率）")
print(txt.table(rows, ["n", "真正的晃動", "傳統", "HC1", "HC3"]))
