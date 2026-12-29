"""首月 NT$1 的信，把退訂算進去之後，18 個月內收得回多少。會用到示範解答。"""
import numpy as np

from case import COUPON, FEE, MARGIN, SHIP, est, txt, world
from check import SENT, data, load

d = data("letters")[0]
cash = MARGIN * d.orders + d.card * (FEE - SHIP * d.orders)
per = est.diff(cash[d.invited == 0], cash[d.invited == 1])
cost = COUPON * SENT[1]
print(f"[每封信] 每四週 {per.est:+.2f} 元（{per.lo:.2f}～{per.hi:.2f}），首月優惠平均少收 {cost:.1f} 元")
churn = world.card_churn()[0]
v = churn[churn.invite == 1]
t, s, _ = est.km(v.months_seen, v.cancelled)
stay = lambda k: np.r_[1, s][np.searchsorted(t, np.arange(k) * 28 / 30.44, "right")]   # 每一期開始時還在訂的比例
rows = []
for k in (6, 13, 19):
    full, left = k, stay(k).sum()
    rows.append([f"{k} 期（約 {k * 28 / 30.44:.0f} 個月）", f"{100 * stay(k)[-1]:.0f}%", f"{per.est * full:.0f}", f"{left:.1f}", f"{per.est * left:.0f}（{per.lo * left:.0f}～{per.hi * left:.0f}）"])
print(txt.table(rows, ["", "最後一期還在訂", "沒人退訂時收回", "實際等於幾期", "算進退訂收回"]))
left = stay(19).sum()
print(f"[優惠要壓到多少] 19 期內回本：每封最多少收 {per.est * left:.0f} 元，也就是每張卡 {per.est * left / SENT[1]:.0f} 元，現在是 {COUPON} 元")
