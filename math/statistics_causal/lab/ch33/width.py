"""窗子多大的公式：先用很細的格子算出三角核的兩個常數，再和模擬對答案。"""
import numpy as np
from common import poly, sim, txt

u = (np.arange(20_000) + 0.5) / 20_000  # 一側的位置，0 是門檻、1 是窗子邊緣
for name, w in (("每人一樣重", np.ones_like(u)), ("越近越重（三角核）", 1 - u)):
    du = u - np.average(u, weights=w)
    a = w / w.sum() - np.average(u, weights=w) * w * du / (w * du * du).sum()  # 端點高度 ＝ Σ a × y
    print(f"  {name}：變異常數 {len(u) * (a * a).sum():.2f}，彎曲留下的偏誤 {a @ (u * u / 2):+.4f} × 曲率 × h²")

n, sd, curve, rows = 4_000, 1.0, -4.0, []  # 位置在 −1～1 均勻分布；左邊是直線，右邊的曲率是 −4，沒有落差
noise = 2 * 4.8 * sd ** 2 / (n * 0.5)
best = (100 * noise / curve ** 2) ** 0.2
for h in (0.2, 0.35, round(best, 2), 0.7, 0.95):
    e = []
    for g in map(np.random.default_rng, np.random.SeedSequence(330).spawn(800)):
        x = g.uniform(-1, 1, n)
        e.append(poly(2 + x + np.where(x > 0, curve * x * x / 2, 0) + g.normal(0, sd, n), x, h, 1)[0])
    q, b, s = sim.score(e, 0), -curve * h * h / 20, np.sqrt(noise / h)
    rows.append([f"{h:.2f}", f"{b:.3f}", f"{q['bias']:.3f}", f"{s:.3f}", f"{q['sd']:.3f}", f"{np.hypot(b, s):.3f}", f"{q['rmse']:.3f}"])
print(f"[公式說最好的窗子是 ±{best:.2f}]")
print(txt.table(rows, ["窗子", "偏誤：公式", "模擬", "晃動：公式", "模擬", "典型誤差：公式", "模擬"]))
