"""三種世界各 1,000 份資料：偏誤、晃動、RMSE、命中率。目標都是「每個上線中的區週一票」。"""
from scipy import stats

from common import SHARE, by_cohort, cs, est, estimate, impute, np, panel, sim, twfe, txt, weights

HOW = [("迴歸（TWFE）", weights(twfe)), ("CS，對照從沒上線", weights(lambda A: cs(A, "never"))), ("CS，對照還沒上線", weights(cs)), ("補值法", weights(impute))]
crit = stats.t.ppf(0.975, 36)                                      # 40 區分四批
for title, kw in (("效果會長大、各批不同", {}), ("每區每週都固定 +12", dict(homogeneous=True)), ("第一批本來就漲得比較快", dict(parallel=False))):
    out = []
    for s in range(1000):
        Y, who, effect, *_ = panel(seed=20000 + s, **kw)
        real = (SHARE * by_cohort(effect, who)).sum()
        out.append([estimate(Y, who, W) for _, W in HOW])
    v, se = np.moveaxis(np.array(out), -1, 0)
    rows = []
    for k, (name, _) in enumerate(HOW):
        r = sim.score(v[:, k], real, v[:, k] - crit * se[:, k], v[:, k] + crit * se[:, k])
        rows.append([name, f"{r['mean']:+.1f}", f"{r['bias']:+.1f}", f"{r['sd']:.1f}", f"{r['rmse']:.1f}", f"{r['cover']:.0%}"])
    print(f"[{title}] 真值 {real:+.1f}")
    print(txt.table(rows, ["", "平均", "偏誤", "晃動", "RMSE", "區間命中"]))
