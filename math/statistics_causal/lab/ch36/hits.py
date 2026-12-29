"""120 週、80 週時降價：三種標準誤的 95% 區間各套中幾成。"""
from common import CUT, PHI, SHOCK, WEEKS, ar1, ar_fit, design, near, np, sim, txt

E = ar1(np.random.default_rng(36), PHI, SHOCK, 4000, WEEKS)  # 只有雜訊；真值都是 0，加上任何真值結果相同


def one(X):
    bread = np.linalg.inv(X.T @ X)
    B = E @ X @ bread
    left, k = E - B @ X.T, X.shape[1]
    cols = range(6, k)
    out = {"每週當成獨立": [np.abs(B[:, j]) < 1.96 * np.sqrt((left ** 2).sum(1) / (WEEKS - k) * bread[j, j]) for j in cols]}
    for lags in (4, 8):
        hit = []
        for j in cols:
            s = left * (X @ bread[j])                        # 每一週對這個係數的貢獻
            var = (s ** 2).sum(1)
            for h in range(1, lags + 1):
                var += 2 * (1 - h / (lags + 1)) * (s[:, h:] * s[:, :-h]).sum(1)
            hit.append(np.abs(B[:, j]) < 1.96 * np.sqrt(var))
        out[f"Newey–West {lags} 期"] = hit
    fits = [ar_fit(e, X)[:2] for e in E[:1000]]
    out["把記憶寫進模型"] = [np.array([abs(b[j]) < 1.96 * s[j] for b, s in fits]) for j in cols]
    real = [np.sqrt((bread @ X.T @ near(PHI, WEEKS) @ X @ bread)[j, j]) * SHOCK / np.sqrt(1 - PHI ** 2) for j in cols]
    return out, B[:, 6:].std(0), real


jump, sd, real = one(design(shape="jump"))
mean, sd2, real2 = one(design())
print(f"[套中真值的比例] 降價前 {CUT} 週、降價後 {WEEKS - CUT} 週；前三列 4,000 次，最後一列 1,000 次")
print(txt.table([[k] + [f"{sim.rate(h)[0]:.0%}" for h in (*jump[k], mean[k][0])] for k in jump], ["標準誤怎麼算", "水準", "斜率", "40 週平均"]))
print(f"  真正的晃動：水準 {sd[0]:.2f}、斜率 {sd[1]:.3f}、平均 {sd2[0]:.2f}；用公式算 {real[0]:.2f}、{real[1]:.3f}、{real2[0]:.2f}")
