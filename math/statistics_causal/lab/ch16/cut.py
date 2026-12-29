"""用分派時就知道的欄位切開，看比例歪在哪裡。"""
import numpy as np
from common import est, heads, txt, world

df, _ = world.checkout_ab(drop=0.35)
df["week"] = np.where(df.day < 7, "第一週", "第二週")
df["pre"] = np.select([df.orders_pre == 0, df.orders_pre <= 2], ["前期 0 單", "前期 1–2 單"], "前期 3 單以上")
names = {"old_phone": ["新手機", "舊手機"], "new_user": ["老用戶", "新用戶"]}


def scan(d, cols):
    rows = []
    for c in cols:
        for v, g in d.groupby(c):
            a, b = heads(g.arm)
            rows.append((est.srm([a, b]), [names[c][v] if c in names else v, f"{a:,}", f"{b:,}", f"{b / a:.3f}"]))
    return txt.table([r + [f"{p:.2g}"] for p, r in rows], ["切法", "舊版", "新版", "新版÷舊版", "p"])


print("[第一刀] 全部的人")
print(scan(df, ["week", "new_user", "pre", "old_phone"]))
print("[第二刀] 只看新手機")
print(scan(df[df.old_phone == 0], ["week", "new_user", "pre"]))
