"""降價前後各要多少週：直接用公式算標準誤（雜訊的記憶 0.55、每週新衝擊 3.2 千單）。"""
from common import PHI, SHOCK, columns, design, forecast, near, np, txt, world


def error(pre, post):
    X = design(pre + post, pre, "level")
    H = np.linalg.solve(X.T @ X, X.T)
    return np.sqrt((H @ near(PHI, pre + post) @ H.T)[6, 6]) * SHOCK / np.sqrt(1 - PHI ** 2)


after = (4, 12, 26, 40, 104)
print("[平均效果的標準誤，千單] 假設效果是一次跳上去")
print(txt.table([[f"降價前 {p} 週"] + [f"{error(p, q):.1f}" for q in after] for p in (26, 40, 52, 80, 104, 156, 260)],
                [""] + [f"後 {q} 週" for q in after]))
y = world.fee_change()[0].y.to_numpy()
m, V, _ = forecast(y[:80], 40)
print("[只用降價前 80 週往後預測，實際減預測] 平均每週多幾千單")
for k in (4, 12, 26, 40):
    print(f"  前 {k:>2} 週  {(y[80:80 + k] - m[:k]).mean():+.1f} ± {1.96 * np.sqrt(V[:k, :k].mean()):.1f}")
