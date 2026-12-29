"""最小的例子：甲區第 2 週上線、乙區第 3 週上線。沒有季節、沒有雜訊，效果全部是正的。"""
from common import est, np, txt

rows = []
for name, a2, a3, b3 in (("效果固定 +4", 4, 4, 4), ("甲的效果長大到 +8", 4, 8, 4), ("甲的效果長大到 +16", 4, 16, 4)):
    y = np.array([0, a2, a3, 0, 0, b3], float)                   # 甲三週、乙三週
    on = np.array([0, 1, 1, 0, 0, 1], float)
    X = np.column_stack([on, np.repeat([1, 0], 3), np.repeat([0, 1], 3), np.tile([0, 1, 0], 2), np.tile([0, 0, 1], 2)])
    b = np.linalg.lstsq(X, y, rcond=None)[0][0]
    good, bad = (a2 - 0) - (0 - 0), (b3 - 0) - (a3 - a2)          # 甲對乙（第 1→2 週）；乙對甲（第 2→3 週）
    assert np.isclose(b, (good + bad) / 2) and np.isclose(b, a2 + b3 / 2 - a3 / 2)
    rows.append([name, f"+{a2}、+{a3}", f"+{b3}", f"{(a2 + a3 + b3) / 3:+.1f}", f"{good:+d}", f"{bad:+d}", f"{b:+.1f}"])
print(txt.table(rows, ["", "甲第 2、3 週", "乙第 3 週", "真正的平均", "甲對乙", "乙對甲", "迴歸係數"]))
