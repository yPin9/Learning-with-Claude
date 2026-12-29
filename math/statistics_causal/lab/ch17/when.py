"""什麼時候該開：照時段看真正的差別，比較三種上線規則。"""
import numpy as np
from common import CLOCK, city, run, txt, wmean

towns = [city(2000 + s) for s in range(30)]


def rule(on):
    """on 是 24 格的 0/1。回傳全日平均分鐘。"""
    tot = np.zeros(2)
    for t in towns:
        a = np.broadcast_to(on, t[0].shape)
        old, new = run(t, t[0] * a)
        tot += (np.where(a == 1, new, old) * t[0]).sum(), t[0].sum()
    return tot[0] / tot[1]


k = np.arange(24)
rules = [("全部舊法", 0 * k), ("全部新法", 0 * k + 1), ("只在 11:30–13:30 與 17:00–21:00", ((k >= 3) & (k < 7)) | ((k >= 14) & (k < 22))),
         ("只在 18:00–20:00", (k >= 16) & (k < 20))]
base = rule(rules[0][1])
print("[上線規則] 30 個兩週的平均")
print(txt.table([[n, f"{rule(v):.1f}", f"{rule(v) - base:+.1f}"] for n, v in rules], ["規則", "平均分鐘", "和全部舊法比"]))
