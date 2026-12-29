"""1% → 10% → 50% 逐步放量，每小時檢查一次護欄，超標就自動退回舊版。流量與故障大小都是假設。"""
import numpy as np

PER_HOUR = 800                       # 上班時間每小時打開表單的次數（假設：32,000 人、每兩週約 2.6 次）
STAGES = [(0.01, 10), (0.10, 10), (0.50, 20)]  # 比例、觀察幾個上班小時
BASE, REPS = 0.604, 4000             # Ch 2 的完成率基準
MIN_N = 50                           # 新版不到 50 次嘗試不判斷
rng = np.random.default_rng(33)


def simulate(drop, limit):
    """drop：新版完成率少幾個百分點。回傳停下來的時間（沒停是 nan）、停之前受影響的嘗試數、停在哪一階段。"""
    stop, hurt, where = np.full(REPS, np.nan), np.zeros(REPS), np.full(REPS, -1)
    hour, live = 0, np.ones(REPS, bool)
    for k, (share, hours) in enumerate(STAGES):
        n_new = n_old = 0; new = np.zeros(REPS); old = np.zeros(REPS)  # 換比例就重新累計，避免 Ch 19 的辛普森
        for _ in range(hours):
            hour += 1
            a, b = round(PER_HOUR * share), round(PER_HOUR * (1 - share)) if share < 0.5 else round(PER_HOUR * 0.5)
            n_new += a; n_old += b
            new += rng.binomial(a, BASE - drop, REPS); old += rng.binomial(b, BASE, REPS)
            hurt += a * live
            if n_new < MIN_N: continue
            p = (new + old) / (n_new + n_old)
            z = (new / n_new - old / n_old) / np.sqrt(p * (1 - p) * (1 / n_new + 1 / n_old))
            hit = live & (z < -limit)
            stop[hit], where[hit] = hour, k; live &= ~hit
    return stop, hurt, where


for name, drop in (("表單送不出去（完成率歸零）", BASE), ("手機版壞掉（少 20 個百分點）", 0.20), ("變難用（少 5 個百分點）", 0.05), ("其實沒差", 0.0)):
    stop, hurt, where = simulate(drop, 3)
    s = (where >= 0)
    at = "、".join(f"{int(100 * STAGES[k][0])}% {np.mean(where == k):.0%}" for k in range(3))
    print(f"  {name}：自動停 {s.mean():.1%}（{at}）" + (f"；停下來的中位數是第 {np.nanmedian(stop):.0f} 小時、{np.median(hurt[s]):,.0f} 次嘗試受影響" if s.mean() > 0.5 else ""))
print(f"  對照：一次全開，4 小時後才有人從客服單發現 → {PER_HOUR * 4:,} 次嘗試受影響")
for z in (2, 3, 4):
    print(f"  門檻 z < -{z}：沒差卻被停下 {np.mean(simulate(0, z)[2] >= 0):.1%}；少 5 個百分點抓到 {np.mean(simulate(0.05, z)[2] >= 0):.0%}")
