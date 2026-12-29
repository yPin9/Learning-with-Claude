"""示範分析：從抽籤名單重建資料，用通知信當推力，估每位因為通知才啟用的人多幾單。"""
import sys
from pathlib import Path

HERE = Path(__file__).resolve()
sys.path[:0] = [str(p) for p in HERE.parents if (p / "case.py").exists()]
from case import ACTIVE, COUPON, CUT, FIXED, MARGIN, START, est, np  # noqa: E402


def people(d):
    """分派名單是抽籤當天存的，一人一列。使用紀錄去掉重送的列再接回來，接不上就報錯。"""
    use = d["usage"].drop_duplicates()
    u = d["roster"].merge(use, on="user", how="left", validate="1:1")
    if u.activated.isna().any():
        raise ValueError("有人在名單上，卻沒有使用紀錄")
    return u.assign(orders=u.orders_badge + u.orders_other)


def panel(d):
    r = d["regions"]
    y = r.pivot(index="region", columns="week", values="y").to_numpy()
    late = r.pivot(index="region", columns="week", values="late").to_numpy()
    return y, late, r.groupby("region")["first"].first().to_numpy() == 1


def analyze(d):
    u = people(d)
    pre = u[["orders_pre"]]                                       # 抽籤前就決定的，只用來縮小晃動
    wald = lambda y, m=slice(None): est.iv(y[m], u.activated[m], u.sent[m], pre[m])[0]  # noqa: E731
    main, F = est.iv(u.orders, u.activated, u.sent, pre)
    on, off = u[u.sent == 1], u[u.sent == 0]
    push, always = on.activated.mean() - off.activated.mean(), off.activated.mean()
    coupon = (on.coupons.mean() - off.coupons.mean()) / push      # 每位因為通知才啟用的人，賠幾張券
    line = (COUPON * coupon + FIXED / ACTIVE / push) / MARGIN     # 券 ＋ 分攤的固定費用
    coupon_a = off.coupons[off.activated == 1].mean()             # 自己會啟用的人，賠幾張
    worst = line + COUPON * always * coupon_a / push / MARGIN
    fair = (COUPON * (on.coupons.mean()) + FIXED / ACTIVE) / MARGIN  # 全台、每個人都收到通知：每人要多幾單才打平
    stuck = u[u.old_app == 1]
    per = ACTIVE * MARGIN * push / 1e4                            # 一單換成全台每四週幾萬元

    y, late, first = panel(d)
    after, before = y[:, START:].mean(1), y[:, START - 12:START].mean(1)
    fake = y[:, 12:24].mean(1) - y[:, :12].mean(1)
    weeks = np.arange(20)
    slope = (y[:, :20] - y[:, :20].mean(1, keepdims=True)) @ (weeks - weeks.mean()) / ((weeks - weeks.mean()) ** 2).sum()  # 每區上線前頭 20 週，每週漲幾單
    fixed = est.ols(after - before, np.column_stack([first, np.ones(len(y)), late[:, START - 4:START].mean(1), fake])).at(0)   # 控制挑選依據與走勢
    dip = late[:, START:].mean(1) - late[:, START - 4:START].mean(1)
    worst12 = np.argsort(-late[~first, 8:12].mean(1))[:9]         # 沒上線的 28 區，照同一條規則在第 12 週挑最差的 9 區
    back = (late[~first, 12:24].mean(1) - late[~first, 8:12].mean(1))[worst12].mean()

    s = d["shops"].assign(grow=lambda t: 100 * (t.orders / t.orders_pre - 1))
    jump = lambda t: est.rdd(-t.grow, t.late_pre, CUT, 4)   # noqa: E731  低於 10% 才有資格，所以變號
    three = lambda e: (e[0], e[2], e[3])                          # noqa: E731
    badge, other = wald(u.orders_badge), wald(u.orders_other)
    L = d["letters"]
    seen = L.drop_duplicates()
    sd = u.orders.std() * np.sqrt(1 - est.cuped(u.orders, u.orders_pre, u.sent)[1])
    return dict(
        main=three(main), breakeven=line, sent=len(on), control=len(off), F=F, push=push, always=always, always_pct=100 * always,
        itt=three(est.ols(u.orders, np.column_stack([u.sent, np.ones(len(u)), pre])).at(0)),
        coupon=coupon, coupon_always=coupon_a, breakeven_worst=worst, stuck=three(est.diff(stuck.orders[stuck.sent == 0], stuck.orders[stuck.sent == 1])),
        flip_bypass=(main.est - line) * push, flip_fade=line / main.est,
        money=(main.est - line) * per, money_lo=(main.lo - line) * per, money_hi=(main.hi - line) * per,
        per1000=1000 * push * main.est, per1000_lo=1000 * push * main.lo, per1000_hi=1000 * push * main.hi, per1000_line=1000 * push * line,
        badge=three(badge), other=three(other), moved=-other.est / badge.est, moved_pct=-100 * other.est / badge.est,
        naive=u.orders[u.activated == 1].mean() - u.orders[u.activated == 0].mean(),
        rows_srm=est.srm(L.groupby("sent").size()), users_srm=est.srm(seen.groupby("sent").size()), lost=100 * (1 - seen.sent.sum() / len(on)),
        did=three(est.diff((after - before)[~first], (after - before)[first])), fake=three(est.diff(fake[~first], fake[first])),
        drift=three(est.diff(slope[~first], slope[first])), did_fixed=three(fixed),
        late_drop=dip[first].mean(), late_back=back,
        shop=three(jump(s[s.live == 1])), shop_fake=three(jump(s[s.live == 0])),
        trial_se=sd * np.sqrt(2 / 210_000), trial_line=fair, trial_1000=1000 * fair)
