"""加總會變鐘形：精確地數，不用模擬。"""
import numpy as np

from common import spark, txt

W = 41


def total(p, n):
    out = np.array([1.0])
    for _ in range(n):
        out = np.convolve(out, p)  # 多加一顆：把所有「前面的和 ＋ 這一顆」的組合加起來
    return out


def look(p, n):
    t = total(p, n)
    k = np.arange(len(t))
    mu = t @ k
    sd = np.sqrt(t @ (k - mu) ** 2)
    at = np.rint(mu + np.linspace(-3.2, 3.2, W) * sd).astype(int)
    pic = [t[i] if 0 <= i < len(t) else 0 for i in at]
    return spark(pic), t @ ((k - mu) / sd) ** 3, t[np.abs(k - mu) < 1.96 * sd].sum()


two = total(np.ones(6), 2).astype(int)
print("[兩顆骰子] 點數和 2～12，各有幾種組合：" + " ".join(map(str, two)))
for name, p, ns in (("公平骰子", np.ones(6) / 6, (1, 2, 5, 30)),
                    ("很歪的骰子：0 點 60%、1 點 25%、2 點 10%、6 點 5%", np.array([0.60, 0.25, 0.10, 0, 0, 0, 0.05]), (1, 5, 30, 200))):
    print(f"[{name}] 橫軸是離平均 −3.2 到 +3.2 個標準差")
    for n in ns:
        pic, g, inside = look(p, n)
        print(f"  {n:>3} 顆 │{pic}│ 偏態 {g if abs(g) > 5e-3 else 0:.2f}，±1.96 個標準差內 {100 * inside:.1f}%")
