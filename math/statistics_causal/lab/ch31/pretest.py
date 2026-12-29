"""事前檢查抓得到多大的不平行？處理完全沒有效果，只是第一批每週多漲 δ 單。12 區對 8 區，上線後看 12 週。"""
from scipy import stats

from common import np, txt, wobble

REPS, CRIT = 4000, stats.t.ppf(0.975, 18)
g = np.random.default_rng(31)


def gap(v):
    """v：(次數, 20 區)。前 12 區減後 8 區的差距與標準誤。"""
    a, c = v[:, :12], v[:, 12:]
    return a.mean(1) - c.mean(1), np.sqrt(a.var(1, ddof=1) / 12 + c.var(1, ddof=1) / 8)


rows = []
for before in (4, 8, 15):
    noise = wobble(g, (REPS, 20, before + 12))
    for delta in (0.0, 0.2, 0.4, 0.9):
        y = noise + (np.arange(20) < 12)[:, None] * delta * np.arange(before + 12)
        base = y[:, :, before - 1]                                  # 慣例：和上線前最後一週比
        alarm = np.zeros(REPS, bool)
        for k in range(before - 1):
            d, s = gap(y[:, :, k] - base)
            alarm |= np.abs(d) > CRIT * s                           # 任何一個上線前的係數顯著就算沒過
        t = np.arange(before) - (before - 1) / 2
        d, s = gap(y[:, :, :before] @ t / (t @ t))
        slope = np.abs(d) > CRIT * s                                # 換一種檢查：每區一條上線前的斜率
        d, s = gap(y[:, :, before:].mean(2) - base)
        rows.append([f"{before}", f"{delta:.1f}", f"{alarm.mean():.0%}", f"{slope.mean():.0%}", f"{d.mean():+.1f}", f"{d[~alarm].mean():+.1f}",
                     f"{np.mean(np.abs(d) > CRIT * s):.0%}"])
print(f"[沒有效果，各 {REPS:,} 次] δ＝第一批每週多漲幾單")
print(txt.table(rows, ["事前幾週", "δ", "逐週檢查響", "斜率檢查響", "DiD 平均", "只看沒響的", "DiD 顯著"]))
