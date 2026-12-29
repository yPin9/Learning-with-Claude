"""全變異數定律：組內 ＋ 組間。"""
import numpy as np

from common import JOINT, VAL, txt, world

px = JOINT.sum(axis=1)
cond = JOINT / px[:, None]  # 已知這週幾單，下週的分布
mu = cond @ VAL
var = cond @ VAL ** 2 - mu ** 2
print("[小表] 已知這週幾單，下週會怎樣")
print(txt.table([[f"這週 {x} 單", f"{px[x]:.1f}", f"{mu[x]:.2f}", f"{var[x]:.2f}"] for x in VAL], ["", "占比", "下週平均", "下週變異"]))
within, between = px @ var, px @ (mu - px @ mu) ** 2
print(f"  平均的平均 {px @ mu:.2f}；組內 {within:.3f} ＋ 組間 {between:.3f} = {within + between:.3f}")

df, _ = world.card_observational()
y, rows = df.orders.astype(float), []
print(f"[六萬人] 辦卡後四週單數的變異 {y.var(ddof=0):.2f}，用不同的欄位分組")
for name, col in (("地址是不是辦公室", "office"), ("40 個營運區", "region"), ("有沒有卡", "card"), ("辦卡前四週幾單", "orders_pre")):
    g = y.groupby(df[col])
    w, m = g.size() / len(y), g.mean()
    a, b = (w * g.var(ddof=0)).sum(), (w * (m - y.mean()) ** 2).sum()
    rows.append([name, f"{a:.2f}", f"{b:.2f}", f"{a + b:.2f}", f"{100 * b / (a + b):.1f}%"])
print(txt.table(rows, ["用什麼分組", "組內", "組間", "合計", "組間占比"]))
