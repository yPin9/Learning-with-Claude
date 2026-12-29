"""同一個勝算比，在不同的起點，代表完全不同的機率變化。"""
from common import np, odds, prob, txt

print("[旋鈕與亮度] 對數勝算每次多 1")
print("  對數勝算 " + "".join(f"{v:>7.0f}" for v in range(-4, 5)))
print("  勝算     " + "".join(f"{np.exp(v):>7.2f}" for v in range(-4, 5)))
print("  機率     " + "".join(f"{prob(v):>7.1%}" for v in range(-4, 5)))
rows = []
for p in (0.01, 0.05, 0.117, 0.3, 0.5, 0.8, 0.95):
    q = prob(np.log(odds(p)) + np.log(3.44))
    rows.append([f"{p:.1%}", f"{q:.1%}", f"{100 * (q - p):+.1f}", f"{q / p:.2f}"])
print("[勝算比都是 3.44]")
print(txt.table(rows, ["原本的機率", "後來的機率", "差幾個百分點", "機率變幾倍"]))
a, b = 0.906, 0.847
print(f"[1999 年的心導管研究] 轉介率 {a:.1%} 與 {b:.1%}：勝算比 {odds(b) / odds(a):.2f}、機率比 {b / a:.2f}、差 {100 * (b - a):+.1f} 個百分點")
