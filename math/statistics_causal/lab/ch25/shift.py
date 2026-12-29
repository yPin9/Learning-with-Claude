"""比例風險不成立：首月過後大退一波，之後兩群相同。看多久，風險比就是多少。"""
from common import NEVER, cox_two, est, np, rmst, show, sim, txt

N, g = 20_000, sim.rng(17)
inv = g.integers(0, 2, N)
clock = g.exponential(size=N)                             # 每人能承受的累積風險
early = np.where(inv == 1, 0.30, 0.10)                    # 第一個月的風險，之後每月都是 0.06
life = np.where(clock < early, clock / early, 1 + (clock - early) / 0.06)
since, rows = np.where(inv == 1, -1.0, NEVER), []
for end in (1, 3, 6, 12, 24):
    t, e = np.minimum(life, end), (life <= end).astype(int)
    gap = rmst(t[inv == 1], e[inv == 1], end)[0] - rmst(t[inv == 0], e[inv == 0], end)[0]
    s = [np.mean(life[inv == k] > end) for k in (0, 1)]
    rows.append([f"{end} 個月", show(*cox_two(t, e, since)), f"{100 * s[0]:.0f}% 對 {100 * s[1]:.0f}%", f"{gap:+.2f}"])
print("[同一批人，只是觀察期不同] 真正的風險比：第一個月 3，之後 1")
print(txt.table(rows, ["看多久", "Cox 風險比", "期末還在", "這段期間少訂幾個月"]))
rows = []
for lo, hi in ((0, 1), (1, 6), (6, 24)):
    k = life > lo
    f = est.cox(np.minimum(life, hi)[k], (life <= hi)[k], inv[k])
    rows.append([f"{lo}～{hi} 個月", show(f.b[0], f.se[0])])
print("[分段看]")
print(txt.table(rows, ["", "風險比"]))
