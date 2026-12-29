"""CS 和補值法怎麼選？兩者都乾淨，差別在用多少上線前的資料。真正的效果固定不變，換雜訊與換不平行的形狀，各 4,000 次。"""
from common import N, ON, SHARE, START, T, WEEK, cs, impute, np, txt, weights

g = np.random.default_rng(32)
REPS = 4000
HOW = [("CS，從沒上線", weights(lambda A: cs(A, "never"))), ("CS，還沒上線", weights(cs)), ("補值法", weights(impute))]
since = (WEEK - START[:, None]) * ON
effect = np.array([34, 22, 12, 0])[:, None] * (1 - np.exp(-(since + 1) / 8)) * ON
real = (SHARE * effect).sum()


def noise(rho):
    """四批的平均起伏；每區每週的標準差都是 8，只換前後週有多像。"""
    e = g.normal(size=(REPS, 4, T))
    for k in range(1, T):
        e[..., k] = rho * e[..., k - 1] + np.sqrt(1 - rho ** 2) * e[..., k]
    return 8 * e / np.sqrt(N)[:, None]


flat = np.zeros((4, T))
early = np.array([1, 0.6, 0.3, 0])[:, None]
drift = early * 0.2 * WEEK                                          # 整段慢慢分開
old = early * -10 * (WEEK <= 8)                                     # 只有最早八週不一樣，之後就平行
rows = []
for name, rho, bend in (("平行，每週獨立", 0.0, flat), ("平行，前後週相關 0.5", 0.5, flat), ("平行，前後週相關 0.98", 0.98, flat),
                        ("整段慢慢分開，相關 0.5", 0.5, drift), ("只有最早八週不平行，相關 0.5", 0.5, old)):
    y = effect + bend + noise(rho)
    v = [(y * W).sum((-1, -2)) for _, W in HOW]
    rows.append([name, *(f"{a.mean() - real:+.1f}／{a.std():.1f}／{np.sqrt(np.mean((a - real) ** 2)):.1f}" for a in v)])
print(txt.table(rows, ["偏誤／晃動／RMSE", *(n for n, _ in HOW)]))
