"""第一批 12 區對從沒上線的 8 區：三種減法、迴歸核對、打開答案。--wrong 漏掉「哪一群」那一欄，應該變紅。"""
import statsmodels.api as sm

from common import change, did, est, np, panel, sys, txt, weeks

p = panel()
A, C = p.Y[p.who == "early"], p.Y[p.who == "never"]
pre, post = weeks(4, 15), weeks(16, 27)
a0, a1, c0, c1 = A[:, pre].mean(), A[:, post].mean(), C[:, pre].mean(), C[:, post].mean()
rows = [["第一批（12 區）", f"{a0:.1f}", f"{a1:.1f}", f"{a1 - a0:+.1f}"], ["沒有上線（8 區）", f"{c0:.1f}", f"{c1:.1f}", f"{c1 - c0:+.1f}"],
        ["兩群相差", f"{a0 - c0:+.1f}", f"{a1 - c1:+.1f}", f"{(a1 - a0) - (c1 - c0):+.1f}"]]
print("[每千位活躍使用者每週單數]")
print(txt.table(rows, ["", "第 4–15 週", "第 16–27 週", "後 − 前"]))

e = did(A, C, pre, post)
print(f"[DiD] 每區先壓成一個數字，12 個對 8 個：{e}")
print(f"  重發標籤 5,000 次的 p ＝ {est.permute(change(C, pre, post), change(A, pre, post)):.4f}")

Y = np.vstack([A, C])[:, 3:27]                                       # 20 區 × 24 週，攤成 480 列
region, week = np.repeat(np.arange(20), 24), np.tile(np.arange(24), 20)
treated, after = (region < 12) * 1.0, (week >= 12) * 1.0
cols = [treated * after, np.ones(480), after] + ([] if "--wrong" in sys.argv else [treated])
fit = est.ols(Y.ravel(), np.column_stack(cols), groups=region)
ref = sm.OLS(Y.ravel(), np.column_stack(cols)).fit(cov_type="cluster", cov_kwds=dict(groups=region))
fe = est.twfe(Y.ravel(), treated * after, region, week)
ok = np.allclose([fit.b[0], fe.est, ref.params[0]], e.est) and np.isclose(fit.se[0], ref.bse[0])
print(f"[迴歸] 交互作用項 {fit.b[0]:+.3f}、區與週各一欄 {fe.est:+.3f}；以區聚類的標準誤 {fit.se[0]:.2f}（上面是 {e.se:.2f}）  {'ok' if ok else '和手算不符'}")
print(f"[答案] 這 12 區、這 12 週真正的平均效果 {p.effect[p.who == 'early'][:, post].mean():+.1f}")
sys.exit(not ok)
