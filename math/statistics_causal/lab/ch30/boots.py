"""最近鄰配對：標準誤不能用一般的自助法。"""
from common import np, sim, txt

R, B = 1_000, 100


def nearest(x1, x0, there):
    """x0 已排序；there 是 (B, n0)，這次重抽有沒有抽到那一位。回傳每位 x1 最近的在場者，(B, n1)。"""
    n0, spot = len(x0), np.searchsorted(x0, x1)
    here = np.where(there, np.arange(n0), -1)
    prev = np.maximum.accumulate(here, axis=1)
    after = np.minimum.accumulate(np.where(there, np.arange(n0), n0)[:, ::-1], axis=1)[:, ::-1]
    prev, after = np.pad(prev, ((0, 0), (1, 0)), constant_values=-1)[:, spot], np.pad(after, ((0, 0), (0, 1)), constant_values=n0)[:, spot]
    wide = np.r_[x0, np.inf, -np.inf]  # 索引 n0 → 右邊沒有人；索引 −1 → 左邊沒有人
    return np.where(x1 - wide[prev] <= wide[after] - x1, prev, after)


def once(g, n1, n0):
    x1, x0, y0 = g.random(n1), np.sort(g.random(n0)), g.normal(size=n0)
    y1 = 0.5                                       # 有處理的人結果固定，晃動全部來自替身
    est = y1 - y0[nearest(x1, x0, np.ones((1, n0), bool))].mean()
    there = g.multinomial(n0, np.full(n0, 1 / n0), B) > 0
    votes = g.multinomial(n1, np.full(n1, 1 / n1), B)
    reps = y1 - (votes * y0[nearest(x1, x0, there)]).sum(1) / n1
    return est, reps.std(ddof=1)


rows = []
for n1, n0 in ((100, 500), (100, 100), (500, 50)):
    r = sim.repeat(lambda g: once(g, n1, n0), R, seed=303)
    real, boot = r[:, 0].std(ddof=1), r[:, 1].mean()
    hit, err = sim.rate(np.abs(r[:, 0] - 0.5) < 1.96 * r[:, 1])
    rows.append([f"{n1}", f"{n0}", f"{real:.3f}", f"{boot:.3f}", f"{boot / real:.2f}", f"{100 * hit:.1f}% ± {100 * err:.1f}"])
print(f"[{R:,} 份資料，每份重抽 {B} 次] 一欄背景、1 對 1、可重複使用替身")
print(txt.table(rows, ["有處理", "沒處理", "真正的晃動", "自助法說的", "比值", "95% 區間命中"]))
