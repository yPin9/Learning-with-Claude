"""James–Stein：打擊率的例子，以及「總和一定比較準、某一個可能更糟」。"""
import numpy as np

from common import sim, txt


def james_stein(y, var):
    """往平均收。y 最後一軸是要估的很多個東西，var 是每個的雜訊變異。"""
    m = y.mean(-1, keepdims=True)
    c = 1 - (y.shape[-1] - 3) * var / ((y - m) ** 2).sum(-1, keepdims=True)
    return m + c * (y - m), c


y = np.array([18, 17, 16, 15, 14, 14, 13, 12, 11, 11, 10, 10, 10, 10, 10, 9, 8, 7]) / 45  # 1970 年球季，每人前 45 個打數
z, c = james_stein(y, y.mean() * (1 - y.mean()) / 45)
print(f"[18 位打者] 總平均 {y.mean():.3f}，保留 {c[0]:.3f}｜Clemente {y[0]:.3f} → {z[0]:.3f}，Munson {y[16]:.3f} → {z[16]:.3f}")
g, K, R = sim.rng(1), 18, 200_000
shapes = [("全部一樣", np.zeros(K)), ("差異和雜訊差不多", np.linspace(-1.65, 1.65, K)), ("差異是雜訊的十倍", 10 * np.linspace(-1.65, 1.65, K)), ("十七個一樣、一個很特別", np.r_[np.zeros(K - 1), 5])]
rows = []
for name, t in shapes:
    x = t + g.normal(size=(R, K))
    e = (james_stein(x, 1)[0] - t) ** 2
    rows.append([name, "1.00", f"{e.mean():.2f}", f"{e[:, :-1].mean():.2f}", f"{e[:, -1].mean():.2f}"])
print(f"[{K} 個東西，每個量一次，雜訊變異 1，{R:,} 次] 平均平方誤差\n" + txt.table(rows, ["真相長什麼樣", "各看各的", "收縮", "前 17 個", "最後那個"]))
rows = [[k, f"{np.mean((james_stein(x, 1)[0]) ** 2):.2f}"] for k in (4, 5, 10, 50) for x in [g.normal(size=(R, k))]]
print("[真相全部一樣，但要估的東西只有幾個] 收縮的平均平方誤差（各看各的是 1.00）\n  " + "　".join(f"{k} 個 {v}" for k, v in rows))
