"""參考解答（示範）。兩份報表共用一個習慣：先說清楚數字的對象，再決定拿它做什麼。"""
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from factory import LINE, MONTHS, est  # noqa: E402

AHEAD = 3                                                       # 預測接下來幾個月


# ── 一、退訂 ─────────────────────────────────────────────────
def still(t, e, month):
    """Kaplan–Meier 在第 month 個月的 (存活率, 下緣, 上緣)。區間在 ln(−ln S) 的尺度上算（Ch 25 第三節）。"""
    times, s, se = est.km(t, e)
    i = np.searchsorted(times, month, "right") - 1
    v, w = np.log(-np.log(s[i])), 1.96 * se[i] / abs(s[i] * np.log(s[i]))
    return s[i], np.exp(-np.exp(v + w)), np.exp(-np.exp(v - w))


def rmst(t, e, limit):
    """頭 limit 個月平均訂幾個月，和它的標準誤：曲線下的面積（Ch 25 第七節）。"""
    times, s, _ = est.km(t, e)
    times, s = times[times < limit], s[times < limit]
    width = np.diff(np.r_[0, times, limit])
    after = np.cumsum((width[1:] * s)[::-1])[::-1]
    n = len(t) - np.searchsorted(np.sort(t), times, "left")
    d = np.bincount(np.searchsorted(times, t[(e == 1) & (t < limit)]), minlength=len(times))
    return width @ np.r_[1, s], np.sqrt(np.sum(after ** 2 * d / (n * np.maximum(n - d, 1))))


def churn_report(df):
    t, e, k = df.months_seen.to_numpy(), df.cancelled.to_numpy(), df.invite.to_numpy()
    (a0, s0), (a1, s1) = (rmst(t[k == i], e[k == i], 12) for i in (0, 1))
    gap = est.wrap(a1 - a0, np.hypot(s0, s1))
    # 比例風險：第一個月和之後各算一次風險比，差太多就不能用一個數字代表
    early = est.cox(np.minimum(t, 1), e * (t <= 1), k)
    late = est.cox(t[t > 1], e[t > 1], k[t > 1])
    z = (early.b[0] - late.b[0]) / np.hypot(early.se[0], late.se[0])
    whole = est.cox(t, e, k).at(0)
    ok = bool(abs(z) < 2.58)
    return dict(still12={i: still(t[k == i], e[k == i], 12) for i in (0, 1)}, gap12=(gap.est, gap.lo, gap.hi),
                ph=ok, hr=tuple(np.exp([whole.est, whole.lo, whole.hi])) if ok else None)


def next3(train, who):
    """who 是還在訂的人。回傳每個人接下來三個月退訂的機率；資料沒有看那麼遠的，回傳 NaN。"""
    out = np.full(len(who), np.nan)
    for k in (0, 1):                                            # 兩個管道各有自己的時間形狀，不假設成比例
        d, m = train[train.invite == k], (who.invite == k).to_numpy()
        t, e, pre = d.months_seen.to_numpy(), d.cancelled.to_numpy(), d.orders_pre.to_numpy()
        b = est.cox(t, e, pre).b[0]
        o = np.argsort(t)
        at_risk = np.cumsum(np.exp(b * pre[o])[::-1])[::-1]     # 每個時間點，在場的人合計有多少風險
        H = np.r_[0, np.cumsum(e[o] / at_risk)]                 # 累積風險（Breslow）
        look = lambda v: H[np.searchsorted(t[o], v, "right")]   # noqa: B023,E731
        now = who.months_seen.to_numpy()[m]
        out[m] = 1 - np.exp(-(look(now + AHEAD) - look(now)) * np.exp(b * who.orders_pre.to_numpy()[m]))
    out[who.months_seen.to_numpy() + AHEAD > MONTHS] = np.nan
    return out


# ── 二、店家 ─────────────────────────────────────────────────
def chance_over(df):
    """每一家店真正的遲到率超過合約上限的機率（Ch 27 的後驗）。"""
    a, b, _ = est.beta_binom(df.late, df.orders)
    return est.stats.beta.sf(LINE, a + df.late.to_numpy(), b + (df.orders - df.late).to_numpy())


def warn(df, wrong, miss):
    """放上名單 ⇔ 錯怪的期望損失 (1−P)×wrong 小於漏掉的期望損失 P×miss ⇔ P > wrong ÷ (wrong＋miss)。"""
    P = chance_over(df)
    on = P > wrong / (wrong + miss)
    return dict(shops=df.shop[on].tolist(), wrong=float((1 - P[on]).sum()), missed=float(P[~on].sum()))


# ── 三、哪些話可以寫進報告 ───────────────────────────────────
CAN_SAY = {k: k in "adfhkmn" for k in "abcdefghijklmno"}
