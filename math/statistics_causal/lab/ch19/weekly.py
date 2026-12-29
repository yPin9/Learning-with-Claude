"""逐週的效果：前兩週很好看，然後呢。"""
import numpy as np
from common import est, money, txt, world

df, truth = world.coupon_longterm()
a, b = df[df.arm == 0], df[df.arm == 1]
w = [est.diff(a[f"w{k}"], b[f"w{k}"]) for k in range(1, 27)]
print("[八折券，每人每週多幾單]")
print("\n".join(f"  第 {k:>2} 週 │{'█' * int(round(120 * max(w[k - 1].est, 0)))} {w[k - 1].est:+.3f}（±{1.96 * w[k - 1].se:.3f}）" for k in (1, 2, 3, 4, 5, 6, 8, 12, 16, 20, 26)))
two = w[0].est + w[1].est
half = est.diff(df.early[df.arm == 0] + df.late[df.arm == 0], df.early[df.arm == 1] + df.late[df.arm == 1])
print(f"[半年多幾單] 前兩週共 +{two:.2f}；照這個速度乘 13 ＝ +{13 * two:.1f}；實際量半年 {half.est:+.2f}（{half.lo:+.2f}～{half.hi:+.2f}）")
used = b[["w1", "w2", "w3"]].sum(axis=1).mean()
print(f"[帳] 每人前三週用券 {used:.2f} 單，折掉 NT${50 * used:.0f}；每多一單賺 60，半年要多 {50 * used / 60:.2f} 單才打平")
print(f"  前四週多 {est.diff(a.early, b.early).est:+.2f} 單，所以第 5～26 週還要再多 {50 * used / 60 - est.diff(a.early, b.early).est:.2f} 單")
