"""勝算比不能平均：兩群人的勝算比都是 9，合起來不是 9，而且沒有任何混淆。"""
from common import np, odds, prob, txt

rows = []
base = np.array([0.5, 0.1])
after = prob(np.log(odds(base)) + np.log(9))
for name, p, q in (("愛點外送的一半", base[0], after[0]), ("少點外送的一半", base[1], after[1]), ("合起來", base.mean(), after.mean())):
    rows.append([name, f"{p:.0%}", f"{q:.0%}", f"{odds(q) / odds(p):.2f}", f"{100 * (q - p):+.0f}", f"{q / p:.2f}"])
print(txt.table(rows, ["", "沒收信", "收到信", "勝算比", "百分點", "機率比"]))
