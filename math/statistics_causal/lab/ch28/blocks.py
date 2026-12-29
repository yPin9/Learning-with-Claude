"""三種積木：控制中間那個變數之前與之後的關聯。"""
from common import dag, np, partial, txt

rows = []
for name, text in [("鏈  X → Z → Y", "X -> Z, Z -> Y"), ("叉  X ← Z → Y", "Z -> X, Z -> Y"), ("碰撞  X → Z ← Y", "X -> Z, Y -> Z"),
                   ("碰撞的後代  Z → W", "X -> Z, Y -> Z, Z -> W")]:
    pa = dag.parse(text)
    ctrl = "W" if "W" in pa else "Z"
    d = dag.simulate(pa, seed=28)
    word = lambda s: "斷" if dag.separated(pa, "X", "Y", s) else "通"
    rows.append([name, word(()), f"{partial(d, 'X', 'Y') + 0:+.2f}", ctrl, word((ctrl,)), f"{partial(d, 'X', 'Y', (ctrl,)):+.2f}"])
print("[X 和 Y 的相關] 各 100,000 人，每條箭頭的係數都是 1")
print(txt.table(rows, ["結構", "圖說", "相關", "控制", "圖說", "偏相關"]))
print("[兩個獨立的原因] 餐廳出餐慢 20%、路上塞車 20%，有一件就遲到")
g = np.random.default_rng(29)
slow, jam = g.random((2, 1_000_000)) < 0.2
late = slow | jam
print(txt.table([["全部訂單", f"{100 * slow[jam].mean():.0f}%", f"{100 * slow[~jam].mean():.0f}%"],
                 ["只看遲到的訂單", f"{100 * slow[late & jam].mean():.0f}%", f"{100 * slow[late & ~jam].mean():.0f}%"]],
                ["餐廳出餐慢的比例", "有塞車", "沒塞車"]))
