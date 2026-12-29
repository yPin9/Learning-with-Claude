"""回流券：不看前期單數，係數是負的；放進去，變成正的。"""
from common import coupon, est, np, txt, with_const

df = coupon()
print(txt.table([[f"{'有寄' if k else '沒寄'}", f"{len(q):,}", f"{q.orders_pre.mean():.2f}", f"{q.orders.mean():.2f}"] for k, q in df.groupby("sent")],
                ["", "人數", "前四週單數", "這四週單數"]))
short = est.ols(df.orders, with_const(df.sent))
long = est.ols(df.orders, with_const(df.sent, df.orders_pre))
print(f"  只放回流券            {short.at(1)}")
print(f"  回流券＋前四週單數    {long.at(1)}")
step = est.ols(df.orders, np.column_stack([df.sent, est.dummies(df.orders_pre.clip(upper=12), drop=False)]))
print(f"  前四週單數每個值一欄  {step.at(0)}")
print("  工廠設定的真正效果    +0.4")
