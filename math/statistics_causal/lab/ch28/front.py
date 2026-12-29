"""前門準則：後門關不上，但效果全部經過一個看得到的中間站。"""
from common import dag, est, txt, with_const

GRAPH = "U -> X, U -> Y, X -> M, M -> Y"
COEF = {("X", "M"): 0.5, ("M", "Y"): 0.6}
rows = []
for name, extra, c in [("前提成立", "", {}), ("常客也比較會點進活動頁", ", U -> M", {("U", "M"): 0.3}), ("橫幅還有別條路", ", X -> Y", {("X", "Y"): 0.2})]:
    pa = dag.parse(GRAPH + extra)
    d = dag.simulate(pa, COEF | c, n=400_000, seed=281)
    direct = est.ols(d["Y"], with_const(d["X"])).b[1]
    a = est.ols(d["M"], with_const(d["X"])).b[1]             # X → M：後門被 Y 這個碰撞點擋住
    b = est.ols(d["Y"], with_const(d["M"], d["X"])).b[1]     # M → Y：控制 X 就關上後門
    rows.append([name, f"{direct:+.2f}", f"{a:.2f} × {b:.2f} ＝ {a * b:+.2f}", f"{0.3 + c.get(('X', 'Y'), 0):+.2f}"])
print(txt.table(rows, ["", "直接迴歸", "前門", "真正的總效果"]))
