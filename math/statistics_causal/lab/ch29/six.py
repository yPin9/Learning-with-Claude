"""六種壞控制，各用一張圖產生 400,000 人。真正的總效果都是 0.5。"""
from common import dag, est, txt, with_const

MODELS = [
    ("中介", "X -> Z, Z -> Y", {("X", "Z"): 1.0, ("Z", "Y"): 0.5}),
    ("中介的後代", "X -> M, M -> Y, M -> Z", {("X", "M"): 1.0, ("M", "Y"): 0.5}),
    ("X 與 Y 的共同後果", "X -> Y, X -> Z, Y -> Z", {("X", "Y"): 0.5}),
    ("X 與 U 的共同後果", "X -> Y, X -> Z, U -> Z, U -> Y", {("X", "Y"): 0.5}),
    ("M 型", "X -> Y, U1 -> X, U1 -> Z, U2 -> Z, U2 -> Y", {("X", "Y"): 0.5}),
    ("偏誤放大", "X -> Y, Z -> X, U -> X, U -> Y", {("X", "Y"): 0.5, ("Z", "X"): 1.5}),
]
rows = []
for name, text, coef in MODELS:
    pa = dag.parse(text)
    d = dag.simulate(pa, coef, n=400_000, seed=29)
    b = [est.ols(d["Y"], with_const(d["X"], *[d[k] for k in s])).b[1] for s in ((), ("Z",))]
    late = "之後" if "Z" in dag.descendants(pa, "X") else "之前"
    rows.append([name, late, f"{b[0]:+.2f}", f"{b[1]:+.2f}", dag.backdoor(pa, "X", "Y", ("Z",))[1]])
print(txt.table(rows, ["Z 的角色", "在 X", "不控制", "控制 Z", "後門準則怎麼說（控制 Z 時）"]))
