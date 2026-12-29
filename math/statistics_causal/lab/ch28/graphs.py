"""隨機造很多張圖，檢查「圖的判斷」和「線性模型的精確答案」合不合。--wrong 把碰撞點的規則弄反。"""
import sys

from common import dag, np, txt

if "--wrong" in sys.argv:
    def blocked(pa, path, given=()):  # 錯的版本：把碰撞點當成普通的中間站
        p = path.split()
        return any(p[i] in given for i in range(2, len(p) - 1, 2))
    dag.blocked = blocked

g = np.random.default_rng(280)
NODES = list("ABCDEFG")


def draw():
    """箭頭只從前面指向後面，所以不會有環；每一對有四成機會有箭頭。"""
    pa = {v: set() for v in NODES}
    B = np.zeros((7, 7))
    for j in range(7):
        for i in range(j):
            if g.random() < 0.4:
                pa[NODES[j]].add(NODES[i])
                B[i, j] = g.uniform(0.4, 1.2) * g.choice([-1, 1])
    total = np.linalg.inv(np.eye(7) - B)  # 沿箭頭把係數乘起來、再把所有路加總
    return pa, total, total.T @ total      # 圖、總效果、精確的共變異矩陣（雜訊變異都是 1）


def slope(S, x, y, given):
    """Y 對 X 與 given 迴歸時，X 的係數（母體的精確值，沒有抽樣誤差）。"""
    k = [x, *given]
    return np.linalg.solve(S[np.ix_(k, k)], S[k, y])[0]


sep = dict(cut=[], open=[])
door = dict(ok=[], bad=[])
for _ in range(1500):
    pa, total, S = draw()
    x, y = sorted(g.choice(7, 2, replace=False))
    rest = [i for i in range(7) if i not in (x, y)]
    given = [i for i in rest if g.random() < 0.4]
    names = [NODES[i] for i in given]
    b = slope(S, x, y, given)
    sep["cut" if dag.separated(pa, NODES[x], NODES[y], names) else "open"].append(abs(b))
    door["ok" if dag.backdoor(pa, NODES[x], NODES[y], names)[0] else "bad"].append(abs(b - total[x, y]))
q = lambda v: [f"{len(v):,}", f"{max(v):.3f}", f"{100 * np.mean(np.array(v) < 0.01):.0f}%"]
print("[1,500 張隨機的圖] 七個節點，隨機挑 X、Y 和要控制的變數；數字是精確值，沒有抽樣誤差")
print(txt.table([["圖說 X、Y 斷開", *q(sep["cut"])], ["圖說 X、Y 連通", *q(sep["open"])]], ["X 的係數離 0 多遠", "幾張圖", "最大", "小於 0.01"]))
print(txt.table([["符合後門準則", *q(door["ok"])], ["不符合", *q(door["bad"])]], ["X 的係數離總效果多遠", "幾張圖", "最大", "小於 0.01"]))
bad = max(sep["cut"]) > 1e-8 or max(door["ok"]) > 1e-8
print("  圖說會斷的都斷了、說合格的都沒偏：" + ("不成立" if bad else "ok"))
sys.exit(int(bad))
