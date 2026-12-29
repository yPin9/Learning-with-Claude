"""同一張表，兩個故事。資料的聯合分布完全相同，真正的效果一正一負。"""
from common import np, txt

# (有沒有機器人先接, Z) → (人數, 28 天內有再點餐的人數)。Z＝1 是比較好的那一格
CELL = {(1, 1): (1600, 1280), (1, 0): (400, 160), (0, 1): (700, 595), (0, 0): (1300, 585)}
N = 4_000_000


def rate(x, z=None):
    c = [v for (a, b), v in CELL.items() if a == x and z in (None, b)]
    return sum(k for _, k in c) / sum(n for n, _ in c)


def make(g, story, forced=None):
    """照故事的順序產生資料。forced 是照抽籤決定的 X，等於做一次隨機實驗。"""
    n1, n0 = [sum(CELL[x, z][0] for x in (0, 1)) for z in (1, 0)]
    if story == "甲":  # Z 先決定，再由 Z 決定誰先接
        z = (g.random(N) < n1 / (n1 + n0)).astype(int)
        x = (g.random(N) < np.where(z == 1, CELL[1, 1][0] / n1, CELL[1, 0][0] / n0)).astype(int)
        x = x if forced is None else forced
    else:              # 誰先接用抽籤，Z 是接完之後才發生
        x = g.integers(0, 2, N) if forced is None else forced
        z = (g.random(N) < np.where(x == 1, CELL[1, 1][0] / 2000, CELL[0, 1][0] / 2000)).astype(int)
    p = np.array([[rate(0, 0), rate(0, 1)], [rate(1, 0), rate(1, 1)]])[x, z]
    return x, z, (g.random(N) < p).astype(int)


def gaps(x, z, y):
    d = lambda m: 100 * (y[m & (x == 1)].mean() - y[m & (x == 0)].mean())
    inside = [d(z == k) for k in (1, 0)]
    return d(np.ones(len(x), bool)), inside, z.mean() * inside[0] + (1 - z.mean()) * inside[1]


if __name__ == "__main__":
    rows = []
    for name, z in [("Z 是好的", 1), ("Z 是壞的", 0), ("合計", None)]:
        n = {x: sum(v[0] for (a, b), v in CELL.items() if a == x and z in (None, b)) for x in (0, 1)}
        rows.append([name, f"{n[1]:,}", f"{100 * rate(1, z):.1f}%", f"{n[0]:,}", f"{100 * rate(0, z):.1f}%", f"{100 * (rate(1, z) - rate(0, z)):+.1f}"])
    print("[同一張表] 28 天內有再點餐的比例")
    print(txt.table(rows, ["", "機器人先接", "再點餐", "真人先接", "再點餐", "差（百分點）"]))
    g = np.random.default_rng(28)
    print(f"[兩座工廠各產生 {N:,} 人，再各做一次隨機實驗]")
    rows = []
    for story in "甲乙":
        whole, inside, adj = gaps(*make(g, story))
        trial = gaps(*make(g, story, g.integers(0, 2, N)))[0]
        rows.append([f"故事{story}", f"{whole:+.1f}", f"{inside[0]:+.1f}／{inside[1]:+.1f}", f"{adj:+.1f}", f"{trial:+.1f}"])
    print(txt.table(rows, ["", "合起來比", "分開比（好／壞）", "分開比再加權", "隨機實驗"]))
