"""每一支估計式對答案：對成熟套件、對解析解、或對查得到的表。

uv run python tests/check_est.py            全部檢查
uv run python tests/check_est.py --teeth    故意弄壞估計式，確認檢查真的會變紅（約一分鐘）
uv run python tests/check_est.py --teeth bh km    只弄壞指定的幾支
"""
import contextlib
import io
import sys
import warnings
from pathlib import Path

import numpy as np
import pandas as pd
import statsmodels.api as sm
from scipy import optimize, stats
from statsmodels.stats import multitest, power as smpower, proportion

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from stlab import dag, est, sim, world  # noqa: E402

warnings.filterwarnings("ignore")
G = np.random.default_rng(0)
CHECKS = []


def check(fn):
    CHECKS.append(fn)
    return fn


def near(name, got, want, tol=1e-6):
    got, want = np.asarray(got, float), np.asarray(want, float)
    if got.shape != want.shape or got.size == 0:
        return [f"{name}：形狀不對 {got.shape} 對 {want.shape}"]
    gap = np.max(np.abs(got - want) / np.maximum(1, np.abs(want)))
    return [] if gap <= tol else [f"{name}：差 {gap:.2g}（得到 {got.ravel()[:3]}，應為 {want.ravel()[:3]}）"]


@check
def 平均與比例():
    a, b = G.lognormal(size=200), G.lognormal(0.1, 1.2, 150)
    t = stats.ttest_ind(b, a, equal_var=False)
    ci, e, m = t.confidence_interval(), est.diff(a, b), stats.ttest_1samp(a, 0).confidence_interval()
    w = proportion.proportion_confint(7, 40, method="wilson")
    n = proportion.confint_proportions_2indep(30, 200, 18, 210, method="newcomb")
    d, z = est.diff_prop(18, 210, 30, 200), proportion.proportions_ztest([30, 18], [200, 210])
    return (near("Welch", [e.lo, e.hi, e.p], [ci.low, ci.high, t.pvalue]) + near("單一平均", est.mean(a)[2:4], [m.low, m.high])
            + near("Wilson", est.wilson(7, 40), w) + near("Newcombe", [d.lo, d.hi], n) + near("比例 z 檢定", d.p, z[1]))


@check
def 比值指標():
    """delta method 對以人為單位的自助法；差距要在 3% 內。"""
    df, _ = world.checkout_ab(n=8000)
    r, se = est.ratio(df.orders, df.sessions)
    return near("比值", r, df.orders.sum() / df.sessions.sum()) + near("標準誤", est.boot_ratio(df.orders, df.sessions, 4000).std() / se, 1, 0.04)


@check
def 重抽樣():
    x = G.normal(5, 2, 400)
    lo, hi, d = est.boot(x, reps=8000)
    ref = stats.bootstrap((x,), np.mean, n_resamples=8000, method="percentile", rng=1).confidence_interval
    a, b = G.normal(0, 1, 40), G.normal(0.5, 1, 40)
    return (near("自助標準誤", d.std() / (x.std() / 20), 1, 0.03) + near("自助區間", [lo, hi], [ref.low, ref.high], 0.01)
            + near("排列檢定", est.permute(a, b, 20000), stats.ttest_ind(a, b).pvalue, 0.012))


@check
def 樣本數():
    n = est.n_per_arm(0.2, 1.0)
    ref = smpower.NormalIndPower().solve_power(0.2, power=0.8, alpha=0.05)
    return (near("每組人數", n, np.ceil(ref)) + near("檢定力", est.power(0.2, n, 1), smpower.NormalIndPower().power(0.2, n, 0.05))
            + near("最小可偵測", est.power(est.mde(500, 3.0), 500, 3.0), 0.8, 1e-4))


@check
def 多重比較():
    p = np.r_[G.random(15), G.random(5) * 0.01]
    return (near("Holm", est.holm(p), multitest.multipletests(p, method="holm")[1])
            + near("BH", est.bh(p), multitest.multipletests(p, method="fdr_bh")[1])
            + near("SRM", est.srm([5100, 4900]), stats.chi2.sf(100 ** 2 / 5000 * 2, 1)))


@check
def 變異縮減():
    """CUPED 的縮減比例要等於相關係數平方，估計值要等於加了 x 的迴歸（誤差在標準誤的 5% 內）。"""
    n = 20000
    x, arm = G.normal(size=n), G.integers(0, 2, n)
    y = 0.8 * x + 0.1 * arm + G.normal(size=n)
    e, cut = est.cuped(y, x, arm)
    ref = sm.OLS(y, np.column_stack([np.ones(n), arm, x])).fit(cov_type="HC1")
    return near("縮減比例", cut, np.corrcoef(x, y)[0, 1] ** 2, 1e-3) + near("對迴歸", (e.est - ref.params[1]) / e.se, 0, 0.05) + near("標準誤", e.se / ref.bse[1], 1, 0.01)


@check
def 序貫():
    """經典門檻表（雙尾 0.05、5 次等距檢查）：Pocock 2.413、O'Brien–Fleming 最後一次 2.040。信賴序列用模擬驗證誤報率。"""
    t = np.arange(1, 6) / 5
    z = np.cumsum(G.normal(size=(20000, 200)), axis=1) / np.arange(1, 201)
    lo, hi = est.always_valid(z, 1 / np.sqrt(np.arange(1, 201)), 0.3)
    miss = ((lo > 0) | (hi < 0)).any(1).mean()
    sp = est.gs_bounds(t, shape="spend")
    w = np.cumsum(G.normal(size=(200000, 5)), axis=1) / np.sqrt(5)
    hit = (np.abs(w / np.sqrt(t)) > sp).any(1).mean()
    return (near("Pocock", est.gs_bounds(t, shape="pocock")[0], 2.413, 5e-4) + near("OBF", est.gs_bounds(t)[-1], 2.040, 5e-4)
            + near("alpha 花費的誤報率", hit, 0.05, 0.002) + ([] if 0.005 < miss <= 0.05 else [f"信賴序列誤報率 {miss}"]))


@check
def 迴歸():
    n = 1500
    g = np.repeat(np.arange(50), 30)
    X = np.column_stack([np.ones(n), G.normal(size=n) + G.normal(size=50)[g], G.random(n)])
    y = X @ [1, 0.5, -1] + G.normal(size=50)[g] + G.normal(size=n) * (1 + X[:, 2])
    m, w = sm.OLS(y, X), G.random(n) + 0.2
    lin = near("係數", est.ols(y, X).b, m.fit().params) + near("iid", est.ols(y, X, "iid").se, m.fit().bse)
    lin += near("HC1", est.ols(y, X).se, m.fit(cov_type="HC1").bse) + near("加權", est.ols(y, X, w=w).b, sm.WLS(y, X, w).fit().params)
    lin += near("聚類", est.ols(y, X, groups=g).se, m.fit(cov_type="cluster", cov_kwds=dict(groups=g)).bse)
    lin += near("Newey–West", est.newey_west(y, X, 4).se, m.fit(cov_type="HAC", cov_kwds=dict(maxlags=4, use_correction=False)).bse)
    b = (G.random(n) < 1 / (1 + np.exp(-X @ [0.2, 0.7, -0.5]))).astype(int)
    r = sm.Logit(b, X).fit(disp=0)
    return lin + near("邏輯係數", est.logit(b, X).b, r.params, 1e-5) + near("邏輯標準誤", est.logit(b, X).se, r.bse, 1e-4)


@check
def 工具變數():
    from statsmodels.sandbox.regression.gmm import IV2SLS
    df, tr = world.card_invite()
    e, F = est.iv(df.orders, df.card, df.invited)
    one = np.ones(len(df))
    ref = IV2SLS(df.orders.to_numpy(float), np.column_stack([df.card, one]).astype(float), np.column_stack([df.invited, one]).astype(float)).fit()
    wald = (df.orders[df.invited == 1].mean() - df.orders[df.invited == 0].mean()) / (df.card[df.invited == 1].mean() - df.card[df.invited == 0].mean())
    return near("2SLS", e.est, ref.params[0]) + near("Wald", e.est, wald) + ([] if F > 1000 else ["第一階段太弱"]) + near("離真值幾個標準誤", (e.est - tr["LATE"]) / e.se / 3, 0, 1)


@check
def 觀察資料():
    """只有看得到的混淆時，配對、加權、雙重穩健都要在真值的 3.5 個標準誤內；AIPW 標準誤對自助法。"""
    df, tr = world.card_observational(confounding="observed")
    X = np.column_stack([np.ones(len(df)), np.log1p(df.orders_pre), df.dist, df.tenure])
    e = 1 / (1 + np.exp(-X @ est.logit(df.card, X).b))
    Z = np.column_stack([np.ones(len(df)), df.orders_pre, df.dist, df.tenure, df.office])
    m = [Z @ est.ols(df.orders[df.card == k], Z[df.card == k]).b for k in (1, 0)]
    a, i, att = est.aipw(df.orders, df.card, e, *m), est.ipw(df.orders, df.card, e), est.ipw(df.orders, df.card, e, "ATT")
    M = est.match(df.orders, df.card, np.column_stack([df.orders_pre, df.dist, df.tenure]), 5)
    w = np.where(df.card == 1, 1 / e, 1 / (1 - e))
    return (near("AIPW", (a.est - tr["ATE"]) / a.se / 3.5, 0, 1) + near("IPW", (i.est - tr["ATE"]) / i.se / 3.5, 0, 1)
            + near("IPW ATT", (att.est - tr["ATT"]) / att.se / 3.5, 0, 1) + near("配對 ATT", M, tr["ATT"], 0.1)
            + near("加權後平衡", est.smd(df.orders_pre, df.card, w), 0, 0.05))


@check
def 差異中的差異():
    df, _ = world.rollout(homogeneous=True)
    X = np.column_stack([df.on, est.dummies(df.region, False), est.dummies(df.week)])
    e, ref = est.twfe(df.y, df.on, df.region, df.week), sm.OLS(df.y, X).fit()
    cl = est.ols(df.y, X, groups=df.region)  # 完整虛擬變數版；兩者只差自由度修正
    het, tr = world.rollout()
    r = pd.DataFrame(est.att_gt(het.y, het.region, het.week, het.start), columns=["g", "t", "att"])
    r = r[r.t >= r.g]
    size = het.groupby("start").region.nunique()
    last = het.week.max()
    truth = tr.hidden.assign(start=het.start.values)
    truth = truth[(truth.start > 0) & (truth.week >= truth.start)].groupby(["start", "week"]).effect.mean()
    gap = r.set_index(["g", "t"]).att - truth
    return (near("TWFE 對虛擬變數迴歸", e.est, ref.params.iloc[0] if hasattr(ref.params, "iloc") else ref.params[0]) + near("聚類標準誤", e.se, cl.se[0] * np.sqrt((len(df) - X.shape[1]) / (len(df) - 61)))
            + near("固定效果 +12", e.est, 12, 0.15)
            + near("分批估計的平均誤差", (gap * size.loc[gap.index.get_level_values(0)].values).sum() / size.loc[gap.index.get_level_values(0)].sum(), 0, 2.5)
            + ([] if len(gap) == sum(last - g + 1 for g in (16, 28, 40)) else ["分批估計少算了幾格"]))


@check
def 斷點與合成控制():
    df, tr = world.points_gift()
    e = est.rdd(df.orders, df.points, 300, 80)
    m = (df.points - 300).abs() < 80
    x, k = df.points[m] - 300, 1 - (df.points[m] - 300).abs() / 80
    ref = sm.WLS(df.orders[m], np.column_stack([x >= 0, np.ones(m.sum()), x, x * (x >= 0)]).astype(float), k).fit(cov_type="HC1")
    f, trf = world.points_gift(fuzzy=True)
    fz = est.rdd(f.orders, f.points, 300, 80, f.card)
    p, trs = world.one_region()
    s = trs["start"]
    Y = p.drop(columns="week").to_numpy()
    w = est.synth(Y[:s, 0], Y[:s, 1:])
    best = optimize.minimize(lambda v: np.sum((Y[:s, 0] - Y[:s, 1:] @ v) ** 2), np.full(24, 1 / 24), method="SLSQP", bounds=[(0, 1)] * 24,
                             constraints=dict(type="eq", fun=lambda v: v.sum() - 1), options=dict(maxiter=1000, ftol=1e-12))
    eff = (Y[s:, 0] - Y[s:, 1:] @ w).mean()
    return (near("RDD 對 WLS", [e.est, e.se], [ref.params.iloc[0], ref.bse.iloc[0]]) + near("RDD 真值", (e.est - 1.1) / e.se / 3, 0, 1)
            + near("模糊 RDD 真值", (fz.est - 1.1) / fz.se / 3, 0, 1) + near("權重", [w.sum(), min(w.min(), 0)], [1, 0]) + near("合成控制", eff, trs["mean_effect"], 0.2)
            + near("對通用最佳化器", np.sum((Y[:s, 0] - Y[:s, 1:] @ w) ** 2), best.fun, 1e-3))


@check
def 存活():
    df, tr = world.card_churn()
    t, s, se = est.km(df.months_seen, df.cancelled)
    ref = sm.SurvfuncRight(df.months_seen, df.cancelled)
    c = est.cox(df.months_seen, df.cancelled, df[["invite", "orders_pre"]])
    r = sm.PHReg(df.months_seen, df[["invite", "orders_pre"]], df.cancelled, ties="breslow").fit()
    return (near("KM", s, ref.surv_prob) + near("Greenwood", se[:-1], ref.surv_prob_se[:-1]) + near("Cox", c.b, r.params, 1e-5) + near("Cox 標準誤", c.se, r.bse, 1e-4)
            + near("風險比", np.exp(c.b[0]), tr["hr_invite"], 0.1))


@check
def 收縮與敏感度():
    a, b = 3.0, 20.0
    n = G.integers(5, 300, 4000)
    k = G.binomial(n, G.beta(a, b, 4000))
    fa, fb, post = est.beta_binom(k, n)
    # 遺漏變數公式是恆等式：直接造一個看不見的 u 驗證
    m = 5000
    u = G.normal(size=m)
    d = 0.5 * u + G.normal(size=m)
    y = 1.0 * d + 0.8 * u + G.normal(size=m)
    one = np.ones(m)
    short, full = sm.OLS(y, np.column_stack([d, one])).fit(), sm.OLS(y, np.column_stack([d, u, one])).fit()
    r2_yu = full.tvalues[1] ** 2 / (full.tvalues[1] ** 2 + full.df_resid)
    r2_du = sm.OLS(d, np.column_stack([u, one])).fit().rsquared
    rv = est.robustness(short.tvalues[0], short.df_resid)
    return (near("Beta 平均", fa / (fa + fb), a / (a + b), 0.01) + near("後驗平均", post, (k + fa) / (n + fa + fb))
            + near("遺漏變數公式", short.params[0] - full.params[0], est.ovb_bias(short.bse[0], short.df_resid, r2_yu, r2_du))
            + near("穩健值的定義", est.ovb_bias(short.bse[0], short.df_resid, rv, rv), abs(short.params[0])) + near("E-value", est.e_value(2.0), 2 + np.sqrt(2)))


@check
def 因果圖():
    """d 分離說「斷了」的地方，模擬資料的偏相關要是 0；說「沒斷」的要不是 0。"""
    g = dag.parse("U -> X, U -> Y, X -> M, M -> Y, X -> C, Y -> C, Z -> X")
    d, bad = dag.simulate(g, {("U", "X"): 0.8, ("X", "M"): 0.7}, 200_000), []
    for a, b, s in [("Z", "Y", ()), ("Z", "Y", ("X",)), ("Z", "Y", ("X", "U")), ("Z", "U", ()), ("Z", "U", ("X",)), ("X", "Y", ("U", "M")), ("U", "M", ("X",)), ("X", "Y", ("U", "M", "C"))]:
        S = np.column_stack([np.ones(200_000)] + [d[k] for k in s])
        r = np.corrcoef(*(v - S @ np.linalg.lstsq(S, v, rcond=None)[0] for v in (d[a], d[b])))[0, 1]
        if dag.separated(g, a, b, s) != (abs(r) < 0.01):
            bad.append(f"{a} 與 {b} 給定 {s}：偏相關 {r:.3f}，判斷不符")
    if dag.adjustment_sets(g, "X", "Y") != [("U",)] or dag.backdoor(g, "X", "Y", ("U", "C"))[0]:
        bad.append("後門準則判斷錯")
    try:
        dag.parse("A -> B, B -> A")
        bad.append("有環沒有報錯")
    except ValueError:
        pass
    return bad


@check
def 資料工廠():
    """真值要和很大的樣本對得上；同一個種子要得到同一份資料。"""
    out, (a, ta), (b, _) = [], world.checkout_ab(n=400_000, seed=99), world.checkout_ab(n=400_000, seed=99)
    g = a.groupby("arm")
    e = est.diff_ratio(*(g.get_group(k)[c] for k in (0, 1) for c in ("orders", "sessions")))
    m = est.diff(g.get_group(0).spend, g.get_group(1).spend)
    out += near("結帳真值", (e.est - ta["conversion_lift"]) / e.se / 3.5, 0, 1) + near("金額真值", (m.est - ta["spend_per_user"]) / m.se / 3.5, 0, 1)
    c, tc = world.coupon_longterm(n=300_000, seed=99)
    for col in ("early", "late"):
        d = est.diff(c[col][c.arm == 0], c[col][c.arm == 1])
        out += near(f"八折券 {col}", (d.est - tc[col]) / d.se / 3.5, 0, 1)
    return out + ([] if a.equals(b) else ["同一個種子給了不同資料"])


def run(stop=False):
    bad = 0
    for fn in CHECKS:
        try:
            msgs = fn()
        except Exception as e:  # 檢查自己當掉也算失敗
            msgs = [f"當掉：{type(e).__name__}: {e}"]
        bad += bool(msgs)
        print(f"{'FAIL' if msgs else 'ok  '} {fn.__name__}" + "".join(f"\n       {m}" for m in msgs))
        if stop and bad:
            return bad
    print(f"{len(CHECKS)} 組，{bad} 組失敗")
    return bad


def teeth(only=()):
    """把估計式逐一換成常見的錯誤版本，檢查必須變紅。only 有寫就只弄壞那幾支。"""
    real = {k: getattr(est, k) for k in ("diff", "ratio", "bh", "ols", "iv", "km", "cox", "gs_bounds", "rdd", "ovb_bias", "synth", "twfe")}
    E, r = est.Est, real
    broken = dict(
        diff=lambda a, b, level=0.95: (lambda e: E(e.est, e.se * 0.9, e.lo, e.hi, e.p * 0.5))(r["diff"](a, b, level)),
        ratio=lambda n, d: (r["ratio"](n, d)[0], np.sqrt(0.24 / np.sum(d)) * 0.7),
        bh=lambda p: np.minimum(1, np.asarray(p) * len(p) / 2),
        ols=lambda y, X, se="hc1", groups=None, w=None: r["ols"](y, X, "iid", None, w),
        iv=lambda y, d, z, X=None, groups=None: (E(*r["ols"](y, np.column_stack([d, np.ones(len(y))])).at(0)), 5000),
        km=lambda t, e: r["km"](t, np.ones(len(t))),
        cox=lambda t, e, X, tol=0: r["cox"](t, np.ones(len(t)), X),
        gs_bounds=lambda info, alpha=0.05, shape="obf": np.full(len(info), 1.96),
        rdd=lambda y, x, cut, h, d=None: est.diff(np.asarray(y)[np.asarray(x) < cut], np.asarray(y)[np.asarray(x) >= cut]),
        ovb_bias=lambda se, df, a, b: se * np.sqrt(df) * np.sqrt(a * b),
        synth=lambda t, D: np.full(np.shape(D)[1], 1 / np.shape(D)[1]),
        twfe=lambda y, d, u, t: est.diff(np.asarray(y)[np.asarray(d) == 0], np.asarray(y)[np.asarray(d) == 1]))
    missed, broken = 0, {k: v for k, v in broken.items() if not only or k in only}
    if not broken:
        sys.exit("沒有這支估計式可以弄壞：" + "、".join(only))
    for k, fake in broken.items():
        setattr(est, k, fake)
        with contextlib.redirect_stdout(io.StringIO()) as log:
            red = run(stop=True)
        setattr(est, k, real[k])
        missed += red == 0
        print(f"{'抓到' if red else '漏掉'} 弄壞 {k}" + (f"：{log.getvalue().split('FAIL')[1].splitlines()[1].strip()}" if red else ""))
    return missed


if __name__ == "__main__":
    sys.exit(1 if (teeth(sys.argv[2:]) if sys.argv[1:2] == ["--teeth"] else run()) else 0)
