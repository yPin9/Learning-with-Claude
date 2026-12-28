"""NPS 把 0–10 分壓成三格，丟掉多少資訊？兩組回答都是為了示範而編的。"""
import numpy as np


def nps(x):
    x = np.asarray(x)
    pro, det = (x >= 9).mean(), (x <= 6).mean()
    var = pro + det - (pro - det) ** 2
    return 100 * (pro - det), 196 * (var / len(x)) ** 0.5


before = [1] * 8 + [7] * 6 + [9] * 6  # 八個人非常不滿
after = [6] * 8 + [7] * 6 + [9] * 6   # 同樣八個人變成「還可以」
for name, x in (("改版前", before), ("改版後", after)):
    s, h = nps(x)
    print(f"  {name}：平均 {np.mean(x):.1f}，NPS {s:+.0f}")
print("[同樣的回答分布，樣本數不同時的 95% 誤差範圍]")
for n in (20, 100, 400, 1600):
    s, h = nps(before * (n // 20))
    print(f"  {n:>5} 份：NPS {s:+.0f} ± {h:.0f}")
