"""最大概似，用牛頓法解。--wrong 把曲率一律當成 1/4，應該變紅。"""
import statsmodels.api as sm

from common import card_model, est, np, prob, sys, world

wrong = "--wrong" in sys.argv


def fit(y, X, show=False):
    b = np.zeros(X.shape[1])
    for k in range(200):
        p = prob(X @ b)
        slope = X.T @ (y - p)                                     # 殘差和每一欄的內積，全是 0 就到頂了
        bend = (X * (np.full(len(y), 0.25) if wrong else p * (1 - p))[:, None]).T @ X  # 山頂附近有多彎
        if show and k < 7:
            print(f"  第 {k} 步  平均對數概似 {np.mean(y * np.log(p) + (1 - y) * np.log(1 - p)):.6f}  前期單數的係數 {b[1]:.5f}")
        step = np.linalg.solve(bend, slope)
        b = b + step
        if np.abs(step).max() < 1e-10:
            break
    return b, np.sqrt(np.diag(np.linalg.inv(bend)))


df, _ = world.card_observational()
y, X = card_model(df)
print("[爬山]")
b, se = fit(y, X, show=True)
lib, ref = est.logit(y, X), sm.Logit(y, X).fit(disp=0)
print("  欄位               係數   標準誤  勝算比")
for n, v, s in zip(["截距", "log(1＋前期單數)", "距離（公里）", "註冊（月）", "地址是辦公室"], b, se):
    print(f"  {n:<14}{v:>+8.3f}{s:>8.3f}{np.exp(v):>8.2f}")
ok = np.allclose(b, lib.b, atol=1e-6) and np.allclose(se, lib.se, atol=1e-5) and np.allclose(se, ref.bse, atol=1e-5)
print(f"[對答案] 前期單數：自己寫 {b[1]:.4f}（{se[1]:.4f}）、est.logit {lib.b[1]:.4f}（{lib.se[1]:.4f}）、statsmodels {ref.params[1]:.4f}（{ref.bse[1]:.4f}）  {'ok' if ok else '不符'}")
p = prob(X @ b)
print(f"  預測機率的平均 {p.mean():.4f}，實際持卡率 {y.mean():.4f}；最低 {p.min():.3f}、最高 {p.max():.3f}；殘差和五欄都垂直：{bool(np.abs(X.T @ (y - p)).max() / len(y) < 1e-6)}")
sys.exit(not ok)
