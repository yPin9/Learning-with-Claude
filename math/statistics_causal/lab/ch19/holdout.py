"""保留組：要留多少人、留多久，看得到多小的差距。"""
import numpy as np
from common import est, txt, world

df, _ = world.coupon_longterm()
c = df[df.arm == 0]
y = c.early + c.late
theta = np.cov(y, c.orders_pre)[0, 1] / c.orders_pre.var()
sd, sd2 = y.std(), (y - theta * c.orders_pre).std()
print(f"[每人半年單數] 平均 {y.mean():.1f}、標準差 {sd:.1f}；扣掉前期單數後 {sd2:.1f}")
rows = []
for share in (.01, .02, .05, .10):
    n0, n1 = 600_000 * share, 600_000 * (1 - share)
    m = [2.802 * s * np.sqrt(1 / n0 + 1 / n1) for s in (sd, sd2)]
    rows.append([f"{100 * share:.0f}%", f"{n0:,.0f}", f"{m[0]:.2f}", f"{m[1]:.2f}", f"{100 * m[1] / y.mean():.1f}%"])
print("[60 萬人留幾成] 半年單數，檢定力 80% 看得到的最小差距")
print(txt.table(rows, ["保留比例", "保留人數", "直接比", "扣前期", "占平均"]))
