"""漏掉的東西要多強，1.42 才會掉到 0、掉到打平點 1.27。"""
from common import EVEN, est, fit, np, txt, world

df, _ = world.card_observational(confounding="hidden")
b, se, n = fit(df)
print(f"  有卡的係數 {b:.4f}，傳統標準誤 {se:.4f}，t＝{b / se:.1f}，自由度 {n:,}")
rows = []
for name, goal in [("效果是 0", 0.0), (f"打平點 {EVEN}", EVEN)]:
    q = (b - goal) / b
    low = max(0.0, (b - goal) / se - 1.96)
    f = q * b / se / np.sqrt(n)
    rows.append([name, f"{100 * q:.0f}%", f"{100 * est.robustness(b / se, n, q):.1f}%", f"{100 * est.robustness(low, n):.1f}%", f"{100 * f ** 2 / (1 + f ** 2):.2f}%"])
print(txt.table(rows, ["要翻到哪裡", "要扣掉幾成", "穩健值", "區間碰到就算", "結果全被解釋時"]))
print("[扣掉漏掉的東西之後，還剩多少單] 橫的：它解釋了「誰辦卡」剩餘變異的幾成；直的：解釋了「點幾單」的幾成")
G = (0.005, 0.01, 0.026, 0.05, 0.10, 0.213, 0.30)
print(txt.table([[f"{100 * y:.1f}%", *[f"{b - est.ovb_bias(se, n, y, d) + 0:+.2f}" for d in G]] for y in G], ["", *[f"{100 * d:.1f}%" for d in G]]))
