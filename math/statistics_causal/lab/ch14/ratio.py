"""結帳成功率（比率指標）也能扣：先線性化，再照做。"""
import numpy as np
from common import est, mine, txt, world

df, truth = world.checkout_ab()
arm = df.arm.to_numpy()
r = df.orders.sum() / df.sessions.sum()
line = (df.orders - r * df.sessions) / df.sessions.mean()  # 這個人比「照平均成功率」多成功幾次
r0 = df.orders_pre.sum() / df.sessions_pre.sum()
pre = df.orders_pre - r0 * df.sessions_pre
a, b = df[arm == 0], df[arm == 1]
d = est.diff_ratio(a.orders, a.sessions, b.orders, b.sessions)
plain, (gap, se, _, cut) = est.diff(line[arm == 0], line[arm == 1]), mine(line, pre, arm)
print(f"[結帳成功率] 真值 {100 * truth['conversion_lift']:+.2f} 個百分點")
print(txt.table([[k, f"{100 * e:+.2f}", f"{100 * s:.3f}"] for k, e, s in
                 (("比值相減，delta method", d.est, d.se), ("線性化後相減", plain.est, plain.se), ("線性化＋CUPED", gap, se))], ["做法", "百分點", "標準誤"]))
print(f"  和前期的相關 {np.corrcoef(line, pre)[0, 1]:.2f}，變異只少 {100 * cut:.0f}%")
