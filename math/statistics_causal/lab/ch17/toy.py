"""區塊長度的取捨：最小的模型。一個城市、T 個時段，換了之後要 m 格才穩定。"""
import numpy as np
from common import sim, txt

T, m, tau, REPS = 960, 2, -5.0, 4000


def one(g, size):
    n = T // size
    a = np.repeat(g.integers(0, 2, (REPS, n)), size, axis=1)
    start = np.arange(T) % size < m
    prev = np.pad(a, ((0, 0), (m, 0)), mode="edge")[:, :T]
    eff = tau * np.where(start, prev, a)  # 前 m 格的結果還停在上一段的派法
    e = g.normal(size=(REPS, T))
    noise = np.zeros((REPS, T))
    noise[:, 0] = e[:, 0]
    for k in range(1, T):
        noise[:, k] = .9 * noise[:, k - 1] + np.sqrt(1 - .81) * e[:, k]
    y = eff + 6 * noise
    return (y * a).sum(1) / a.sum(1) - (y * (1 - a)).sum(1) / (1 - a).sum(1)


g, rows = np.random.default_rng(174), []
for size in (2, 4, 8, 16, 32, 64):
    x = one(g, size)
    b, s = x.mean() - tau, x.std(ddof=1)
    rows.append([f"{size}", f"{T // size}", f"{-tau * m / size:+.2f}", f"{b:+.2f}", f"{s:.2f}", f"{np.hypot(b, s):.2f}"])
print(f"[區塊長度] 真值 {tau}，{T} 個時段，殘留 {m} 格，每種 {REPS:,} 次")
print(txt.table(rows, ["幾格一換", "幾個區塊", "公式的偏誤", "模擬的偏誤", "晃動", "典型誤差"]))
