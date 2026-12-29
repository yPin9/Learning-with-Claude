"""事件研究圖：每一段都和上線前四週比。同一張圖畫兩份資料，一份平行、一份本來就漲得比較快。"""
from common import did, est, np, panel, txt, weeks

BINS = [(1, 3), (4, 7), (8, 11), (16, 19), (20, 23), (24, 27)]
for name, kw in (("甲：預設資料", {}), ("乙：parallel=False", dict(parallel=False))):
    p = panel(**kw)
    A, C = p.Y[p.who == "early"], p.Y[p.who == "never"]
    seg = [did(A, C, weeks(12, 15), weeks(a, b)) for a, b in BINS]
    items = [(f"第 {a}–{b} 週", e.est, e.lo, e.hi) for (a, b), e in zip(BINS, seg)]
    items.insert(3, ("第 12–15 週", 0.0, 0.0, 0.0))
    print(f"[{name}] 第一批 − 沒有上線，以第 12–15 週為 0；第 16 週上線")
    print(txt.forest(items, lo=-20, hi=45, cols=46, fmt="{:+.1f}"))
    real = p.effect[p.who == "early"]
    print("  真值（上線後三段）：" + "、".join(f"{real[:, weeks(a, b)].mean():+.1f}" for a, b in BINS[3:]))
    one = [did(A, C, weeks(15, 15), weeks(k, k)) for k in range(1, 15)]
    t = np.arange(1, 16) - 8
    slope = lambda M: M[:, :15] @ t / (t @ t)                       # 每一區上線前 15 週的斜率
    print(f"  逐週看：上線前 14 個係數有 {sum(e.p < 0.05 for e in one)} 個 p < 0.05，最大 {max(e.est for e in one):+.1f}、最小 {min(e.est for e in one):+.1f}")
    print(f"  上線前每週多漲幾單（每區一條斜率）：{est.diff(slope(C), slope(A))}")
    print(f"  第 4–15 週對第 16–27 週的 DiD：{did(A, C, weeks(4, 15), weeks(16, 27)).est:+.1f}，真值 {real[:, weeks(16, 27)].mean():+.1f}")
