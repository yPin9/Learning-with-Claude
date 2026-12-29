"""想知道「不經過中介的效果」時，控制中介要多一個前提：中介和結果沒有共同原因。X 是隨機分派的。"""
from common import dag, est, txt, with_const

rows = []
for name, extra in [("沒有 U", ""), ("U 同時影響 Z 和 Y", ", U -> Z, U -> Y")]:
    d = dag.simulate(dag.parse("X -> Z, Z -> Y, X -> Y" + extra), {("X", "Z"): 0.8, ("Z", "Y"): 0.5, ("X", "Y"): 0.3}, n=400_000, seed=292)
    total, held = est.ols(d["Y"], with_const(d["X"])).b[1], est.ols(d["Y"], with_const(d["X"], d["Z"])).b[1]
    rows.append([name, f"{total:+.2f}", f"{held:+.2f}"])
print(txt.table(rows, ["真正的總效果 0.70、直接效果 0.30", "不控制 Z", "控制 Z"]))
