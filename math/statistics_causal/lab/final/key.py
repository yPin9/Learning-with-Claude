"""檢查器用的帳：從正確清理的資料算出每一種估計目標的打平點。讀了會知道資料壞在哪裡，交件前不要打開。"""
from functools import lru_cache

from case import ACTIVE, COUPON, FIXED, MARGIN, SEED, START, est, load, np

BEFORE = START - 12


@lru_cache(None)
def facts(seed=SEED):
    d = load(seed)
    u = d["roster"].merge(d["usage"].drop_duplicates("user"), on="user", validate="1:1")
    by = u.groupby("sent")[["activated", "coupons"]].mean()
    c0, c1 = by.coupons
    a0, a1 = by.activated
    ever = u[(u.sent == 0) & (u.activated == 1)]
    orders = u.orders_badge + u.orders_other
    cut = est.cuped(orders, u.orders_pre, u.sent)[1]
    Y = d["regions"].y.to_numpy().reshape(40, 40)
    rest = Y[d["regions"]["first"].to_numpy().reshape(40, 40)[:, 0] == 0]
    return dict(push=a1 - a0, always=a0, c0=c0, c1=c1, sd=orders.std(), sd_cuped=orders.std() * np.sqrt(1 - cut), rest=rest[:, START:].mean(1) - rest[:, BEFORE:START].mean(1),
                coupon_c=(c1 - c0) / (a1 - a0), coupon_a=ever.coupons.mean(), sent=(int((u.sent == 0).sum()), int(u.sent.sum())))


def breakeven(target, always=False):
    """打平點，單位和那個估計目標相同。always：把「自己會啟用的人」的券也算進來，並且當作這些人一單都沒多。"""
    f, fixed = facts(), FIXED / ACTIVE
    extra = COUPON * f["always"] * f["coupon_a"] if always else 0
    one = (COUPON * (f["c1"] - f["c0"]) + fixed + extra) / MARGIN              # 每位被通知的人
    if target == "region":                                                     # 12 區有六分之一的人收到通知
        return 250 * (COUPON * (f["c0"] * 5 / 6 + f["c1"] / 6) + fixed) / MARGIN
    return one / f["push"] if target == "complier" else one


def money(target, x):
    """效果是 x 時，全台每四週淨賺幾萬元（固定費用已經扣掉；自己會啟用的人不算）。"""
    per = {"complier": facts()["push"], "notified": 1, "region": 1 / 250}[target]
    return ACTIVE * MARGIN * per * (x - breakeven(target)) / 1e4


def trial_se(unit, n):
    """抽人：兩組各 n 人的標準誤（每人每四週幾單）。抽區：兩組各 n 區（每千人每週幾單）。回傳（可接受的最小, 最大）。"""
    f = facts()
    if unit == "人":
        return f["sd_cuped"] * np.sqrt(2 / n) * 0.9, f["sd"] * np.sqrt(2 / n) * 1.1
    full = f["rest"].std(ddof=1) * np.sqrt(2 / n)
    return 0.6 * full, 1.25 * full
