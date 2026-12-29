"""檢查器自己的考試：合理但和參考解答不同的做法要過，常見的錯要紅在對的地方。"""
import contextlib
import importlib.util
import io
import sys
from pathlib import Path
from types import SimpleNamespace

import check
from factory import LINE, MONTHS, est, np

spec = importlib.util.spec_from_file_location("ref", Path(__file__).parent / "solution" / "reports.py")
S = importlib.util.module_from_spec(spec)
spec.loader.exec_module(S)
REF = {k: k in "adfhkmn" for k in check.CLAIMS}


# ── 退訂報告的各種寫法 ───────────────────────────────────────
def churn(edit=lambda df: df, fix=lambda r, df: r):
    return lambda df: fix(S.churn_report(edit(df)), df)


def cut(z_bar):
    """分三段算風險比，最大和最小差超過 z_bar 個標準誤，就說不成比例。"""
    def f(df):
        r, f3 = S.churn_report(df), []
        t, e, k = df.months_seen.to_numpy(), df.cancelled.to_numpy(), df.invite.to_numpy()
        for lo, hi in ((0, 1), (1, 4), (4, 18)):
            m = t > lo
            c = est.cox(np.minimum(t, hi)[m], (e * (t <= hi))[m], k[m])
            f3.append((c.b[0], c.se[0]))
        a, b = max(f3), min(f3)
        r["ph"] = (a[0] - b[0]) / np.hypot(a[1], b[1]) < z_bar
        whole = est.cox(t, e, k).at(0)
        r["hr"] = tuple(np.exp([whole.est, whole.lo, whole.hi])) if r["ph"] else None
        return r
    return f


def always_ph(r, df):
    w = est.cox(df.months_seen, df.cancelled, df.invite).at(0)
    return r | dict(ph=True, hr=tuple(np.exp([w.est, w.lo, w.hi])))


def pooled(r, df):
    one = S.still(df.months_seen.to_numpy(), df.cancelled.to_numpy(), 12)
    return r | dict(still12={0: one, 1: one})


# ── 預測的各種寫法 ───────────────────────────────────────────
def by_km(train, who, channel=True, since_now=True, stop=True):
    """只用 Kaplan–Meier，不看前期單數。"""
    out, now = np.empty(len(who)), who.months_seen.to_numpy()
    for k in (0, 1):
        d, m = train[train.invite == k] if channel else train, (who.invite == k).to_numpy()
        times, s, _ = est.km(d.months_seen, d.cancelled)
        at = lambda v: np.r_[1, s][np.searchsorted(times, v, "right")]  # noqa: B023,E731
        out[m] = 1 - (at(now[m] + 3) / at(now[m]) if since_now else at(np.full(m.sum(), 3.0)))
    return np.where(now + 3 > MONTHS, np.nan, out) if stop else out


def one_ratio(train, who):
    """整段只用一個風險比的 Cox。"""
    X = lambda d: d[["invite", "orders_pre"]].to_numpy(float)  # noqa: E731
    t, e, b = train.months_seen.to_numpy(), train.cancelled.to_numpy(), est.cox(train.months_seen, train.cancelled, X(train)).b
    o = np.argsort(t)
    H = np.r_[0, np.cumsum(e[o] / np.cumsum(np.exp(X(train) @ b)[o][::-1])[::-1])]
    now = who.months_seen.to_numpy()
    look = lambda v: H[np.searchsorted(t[o], v, "right")]  # noqa: E731
    return np.where(now + 3 > MONTHS, np.nan, 1 - np.exp(-(look(now + 3) - look(now)) * np.exp(X(who) @ b)))


def share(train, who):
    return np.where(who.months_seen + 3 > MONTHS, np.nan, train.cancelled.mean())


# ── 名單的各種寫法 ───────────────────────────────────────────
def pick(rule, wrong=None, missed=None):
    def f(df, W, M):
        P = S.chance_over(df)
        on = rule(df, P, W, M)
        w, m = (1 - P[on]).sum(), P[~on].sum()
        return dict(shops=df.shop[on].tolist(), wrong=float(w if wrong is None else wrong(on, w)), missed=float(m if missed is None else missed))
    return f


def by_draws(df, W, M):
    """用動差法估先驗，再抽樣算機率，不用 beta_binom。"""
    k, n, g = df.late.to_numpy(), df.orders.to_numpy(), np.random.default_rng(0)
    m, w = k.sum() / n.sum(), n / (n + 30)
    B = (w * ((k / n - m) ** 2 - m * (1 - m) / n)).sum() / (w * (1 - 1 / n)).sum()
    s = m * (1 - m) / max(B, 1e-4) - 1
    P = np.mean(g.beta(m * s + k, (1 - m) * s + n - k, (800, len(k))) > LINE, 0)
    on = P * M > (1 - P) * W
    return dict(shops=set(df.shop[on]), wrong=(1 - P[on]).sum(), missed=P[~on].sum())


def flat(df, W, M):
    """每家只看自己：平先驗，不借用別家的資訊。"""
    P = est.stats.beta.sf(LINE, 1 + df.late.to_numpy(), 1 + (df.orders - df.late).to_numpy())
    on = P > W / (W + M)
    return dict(shops=df.shop[on].tolist(), wrong=float((1 - P[on]).sum()), missed=float(P[~on].sum()))


rate = lambda d: (d.late / d.orders).to_numpy()  # noqa: E731
says = lambda **kw: REF | {k: v for k, v in kw.items()}  # noqa: E731
GOOD = {  # 名稱: 換掉哪些零件
    "退訂只用 Kaplan–Meier，不看前期單數": dict(next3=by_km),
    "分三段檢查比例風險，門檻 3": dict(churn_report=cut(3)),
    "動差法加抽樣算機率，回傳集合": dict(warn=by_draws),
    "比較保守，d 和 h 兩句也不寫": dict(CAN_SAY=says(d=False, h=False)),
}
BAD = {  # 名稱: (換掉哪個零件, 第幾段, 一定要紅的字)
    "只看已退訂的人": (dict(churn_report=churn(lambda d: d[d.cancelled == 1])), 0, "自己來的，12 個月還在"),
    "還在訂的當成今天退訂": (dict(churn_report=churn(lambda d: d.assign(cancelled=1))), 0, "自己來的，12 個月還在"),
    "兩個管道畫成一條": (dict(churn_report=churn(fix=pooled)), 0, "首月 1 元，12 個月還在"),
    "相減的方向反了": (dict(churn_report=churn(fix=lambda r, d: r | dict(gap12=tuple(-v for v in np.array(r["gap12"])[[0, 2, 1]])))), 0, "頭 12 個月"),
    "永遠報一個風險比": (dict(churn_report=churn(fix=always_ph)), 0, "只有第一個月不同的世界｜ph"),
    "永遠說不成比例": (dict(churn_report=churn(fix=lambda r, d: r | dict(ph=False, hr=None))), 0, "風險一直是 1.6 倍的世界｜ph"),
    "說不成比例，還是附上風險比": (dict(churn_report=churn(fix=lambda r, d: r | dict(hr=(1.6, 1.5, 1.7)))), 0, "沒有拿一個風險比"),
    "每個人都給同一個退訂比例": (dict(next3=share), 1, "說幾成就是幾成"),
    "沒有從「已經撐到現在」算起": (dict(next3=lambda a, b: by_km(a, b, since_now=False)), 1, "說幾成就是幾成"),
    "預測時不分管道": (dict(next3=lambda a, b: by_km(a, b, channel=False)), 1, "說幾成就是幾成"),
    "整段只用一個風險比去預測": (dict(next3=one_ratio), 1, "只有第一個月不同的世界｜說幾成就是幾成"),
    "超出資料範圍照樣給數字": (dict(next3=lambda a, b: by_km(a, b, stop=False)), 1, "看不到的地方說看不到"),
    "全部回答不知道": (dict(next3=lambda a, b: np.full(len(b), np.nan)), 1, "看得到的都有答案"),
    "報表超過 20% 就上榜": (dict(warn=pick(lambda d, P, W, M: rate(d) > LINE)), 2, "錯怪 9,000、漏掉 3,000｜平均放"),
    "收縮後超過 20% 就上榜，不管代價": (dict(warn=pick(lambda d, P, W, M: est.beta_binom(d.late, d.orders)[2] > LINE)), 2, "錯怪 400、漏掉 2,400｜平均放"),
    "機率過半就上榜，不管代價": (dict(warn=pick(lambda d, P, W, M: P > .5)), 2, "錯怪 400、漏掉 2,400｜平均放"),
    "兩種代價放反了": (dict(warn=pick(lambda d, P, W, M: P > M / (W + M))), 2, "錯怪 9,000、漏掉 3,000｜平均放"),
    "永遠放二十家": (dict(warn=pick(lambda d, P, W, M: P >= np.sort(P)[-20])), 2, "錯怪 400、漏掉 2,400｜平均放"),
    "名單留白，不得罪人": (dict(warn=pick(lambda d, P, W, M: P > 2)), 2, "錯怪 400、漏掉 2,400｜平均放"),
    "每家只看自己，不收縮": (dict(warn=flat), 2, "錯怪 2,500、漏掉 2,500｜你說會錯怪"),
    "名單對，但說沒有錯怪": (dict(warn=pick(lambda d, P, W, M: P > W / (W + M), wrong=lambda on, w: 0.0)), 2, "錯怪 400、漏掉 2,400｜你說會錯怪"),
    "回傳列號，不是店號": (dict(warn=lambda d, W, M: S.warn(d.assign(shop=range(len(d))), W, M)), 2, "店家名單這一段跑不完"),
    "把描述寫成效果": (dict(CAN_SAY=says(b=True)), 3, "b 句"),
    "把自然回落當成電話的功勞": (dict(CAN_SAY=says(o=True)), 3, "o 句"),
    "十五句全部放行": (dict(CAN_SAY=dict.fromkeys(REF, True)), 3, "十五句裡"),
    "十五句全部刪掉": (dict(CAN_SAY=dict.fromkeys(REF, False)), 3, "十五句裡"),
}


def grade(parts, only=None):
    mod = SimpleNamespace(**(dict(churn_report=S.churn_report, next3=S.next3, warn=S.warn, CAN_SAY=REF) | parts))
    with contextlib.redirect_stdout(io.StringIO()):
        return [w for c, w in check.run(mod, "", only) if not c]


STEP = dict(churn_report=0, next3=1, warn=2, CAN_SAY=3)
if __name__ == "__main__":
    miss = 0
    print("[合理的不同做法，要過]")
    for name, parts in GOOD.items():
        red = grade(parts, {STEP[k] for k in parts})
        miss += bool(red)
        print(f"  {'✓' if not red else '✗ 誤擋'} {name}" + "".join(f"\n      {r}" for r in red))
    print("[故意做錯，要紅在對的地方]")
    for name, (parts, step, want) in BAD.items():
        hit = [r for r in grade(parts, {step}) if want in r]
        miss += not hit
        print(f"  {'✓' if hit else '✗ 沒抓到'} {name} → {hit[0] if hit else '應該紅在「' + want + '」'}")
    print(f"{len(GOOD) + len(BAD)} 種，{miss} 種不符預期")
    sys.exit(1 if miss else 0)
