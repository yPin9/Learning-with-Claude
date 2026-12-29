"""小灶外送的資料工廠。公司、數字、機制全部虛構。

每個產生器回傳 (df, truth)。df 是「公司看得到的資料」；truth 封著真正的效果，
有的還附 truth.hidden（看不見的欄位，例如每個人對外送的依賴程度）。
同一個種子永遠得到同一份資料。單位若寫「每四週」就是 28 天。
"""
import numpy as np
import pandas as pd
from scipy import stats

from .truth import Truth

REGIONS = 40
REGION_EFFECT = np.random.default_rng(7).normal(0, 0.18, REGIONS)  # 各營運區的外送習慣，固定不變
CARD_FEE, SHIP_FEE, MARGIN = 129, 45, 60  # 免運卡月費、單趟外送費、沒有免運時每單毛利（含外送費）


def expit(v):
    return 1 / (1 + np.exp(-v))


def _people(g, n):
    """使用者本來的樣子。need 是看不見的「依賴程度」，lam 是沒有卡時每四週的期望單數。"""
    region = g.integers(0, REGIONS, n)
    need = g.normal(size=n)
    tenure = np.clip(g.gamma(2.0, 7.0, n), 1, 72).round(0)  # 註冊幾個月
    dist = np.clip(g.lognormal(0.5, 0.45, n), 0.3, 8).round(1)  # 到最近商圈幾公里
    office = (g.random(n) < 0.45).astype(int)  # 常用地址是辦公室
    lam = np.exp(0.42 + 0.72 * need + REGION_EFFECT[region] + 0.010 * (tenure - 14) - 0.12 * (dist - 1.8) + 0.15 * office)
    pre = g.poisson(lam)
    df = pd.DataFrame(dict(user=np.arange(n), region=region, tenure=tenure, dist=dist, office=office, orders_pre=pre))
    return df, need, lam


def _card_effect(lam, office):
    """一張免運卡讓這個人每四週多點幾單（期望值）。點得多的人多得多，住家地址比辦公室有感。"""
    return (0.30 + 0.13 * lam) * np.where(office == 1, 0.7, 1.25)


def _spend(g, orders):
    """訂單金額：每單對數常態，中位數 NT$230，右尾很長。"""
    base = g.lognormal(np.log(230), 0.55, len(orders))
    return np.where(orders > 0, base * orders, 0).round(0)


def card_observational(n=60_000, confounding="hidden", seed=1):
    """誰想辦卡誰就辦（觀察資料）。
    confounding="observed"：辦不辦只看得到的欄位決定。"hidden"：也看 need，資料裡沒有這一欄。
    app_opens 是辦卡之後的行為（中介），ticket 是「點得多」與「有卡」共同造成的（碰撞點）。"""
    g = np.random.default_rng(seed)
    df, need, lam = _people(g, n)
    score = 0.95 * np.log1p(df.orders_pre) + 0.18 * (df.dist - 1.8) + 0.010 * (df.tenure - 14)
    if confounding == "hidden":
        score = 0.55 * np.log1p(df.orders_pre) + 1.05 * need + 0.18 * (df.dist - 1.8) + 0.010 * (df.tenure - 14)
    elif confounding != "observed":
        raise ValueError(confounding)
    p = expit(-3.0 + score)
    card = (g.random(n) < p).astype(int)
    tau = _card_effect(lam, df.office)
    y0 = g.poisson(lam)
    y1 = y0 + g.poisson(tau)
    df["card"] = card
    df["orders"] = np.where(card == 1, y1, y0)
    df["spend"] = _spend(g, df.orders)
    df["app_opens"] = g.poisson(2 + 1.6 * df.orders + 2.5 * card)
    df["ticket"] = (g.random(n) < expit(-4.2 + 0.28 * df.orders + 1.3 * card)).astype(int)
    d = y1 - y0
    truth = Truth("免運卡（觀察資料）", pd.DataFrame(dict(need=need, lam=lam, p=p, y0=y0, y1=y1)),
                  ATE=d.mean(), ATT=d[card == 1].mean(), ATU=d[card == 0].mean(),
                  selection_bias=y0[card == 1].mean() - y0[card == 0].mean())
    return df, truth


def card_invite(n=60_000, leak=0.0, seed=2):
    """隨機寄送「首月 NT$1」邀請信（工具變數）。leak>0 時，信本身也讓沒辦卡的人多點單（違反排除限制）。"""
    g = np.random.default_rng(seed)
    df, need, lam = _people(g, n)
    base = -3.1 + 0.55 * np.log1p(df.orders_pre) + 1.05 * need + 0.18 * (df.dist - 1.8)
    u = g.random(n)
    c0, c1 = u < expit(base), u < expit(base + 1.6)  # 同一個 u：收到信只會更想辦，沒有唱反調的人
    z = g.integers(0, 2, n)
    card = np.where(z == 1, c1, c0).astype(int)
    y0 = g.poisson(lam)
    y1 = y0 + g.poisson(_card_effect(lam, df.office))
    extra = g.poisson(leak, n) if leak else np.zeros(n, int)
    df["invited"], df["card"] = z, card
    df["orders"] = np.where(card == 1, y1, y0) + extra * z
    d, comp = y1 - y0, c1 & ~c0
    truth = Truth("邀請信實驗", pd.DataFrame(dict(need=need, always=c0, complier=comp, y0=y0, y1=y1)),
                  LATE=d[comp].mean(), ATE=d.mean(), ATT=d[card == 1].mean(), complier_share=comp.mean(),
                  always_share=c0.mean(), ITT=(d * comp).mean() + leak)
    return df, truth


def points_gift(n=40_000, manipulation=False, fuzzy=False, seed=3):
    """近 90 天點數滿 300 自動送一個月免運卡（斷點）。
    manipulation：差一點的人會湊單衝過門檻，而且愛湊單的人本來就點得多。
    fuzzy：過門檻的人只有一部分啟用，沒過的人也有少數自己買。"""
    g = np.random.default_rng(seed)
    df, need, lam = _people(g, n)
    points = lam * 3 * g.lognormal(np.log(24), 0.25, n)
    pushed = np.zeros(n, bool)
    if manipulation:
        near = (points >= 270) & (points < 300)
        pushed = near & (g.random(n) < expit(-0.4 + 1.2 * (need - need[near].mean())))
        points = np.where(pushed, 300 + g.exponential(5, n), points)
    points = points.round(1)
    over = points >= 300
    if fuzzy:
        card = np.where(over, g.random(n) < 0.72, g.random(n) < expit(-3.4 + 0.004 * points)).astype(int)
    else:
        card = over.astype(int)
    tau = 1.1 + 0.0015 * (points - 300)
    y0 = g.poisson(lam * (1 + 0.15 * pushed))
    df["points"], df["card"] = points, card
    df["orders"] = y0 + g.poisson(np.clip(tau, 0.1, None)) * card
    return df, Truth("點數送卡", pd.DataFrame(dict(need=need, pushed=pushed, y0=y0)), effect_at_cutoff=1.1)


COHORTS = {"early": 16, "mid": 28, "late": 40, "never": 0}  # 各批開始的週次；0＝整段期間都沒開


def rollout(weeks=60, parallel=True, homogeneous=False, seed=4):
    """免運卡分四批在 40 個營運區上線（分批採用的面板資料）。y＝每千位活躍使用者每週單數。
    效果會隨上線時間長大，而且先上線的區效果較大；homogeneous=True 時每區每週都固定 +12。
    parallel=False：先上線的區本來就成長得比較快。"""
    g = np.random.default_rng(seed)
    label = np.repeat(["early", "mid", "late", "never"], [12, 12, 8, 8])
    label = label[g.permutation(REGIONS)]
    start = np.array([COHORTS[c] for c in label])
    t = np.arange(1, weeks + 1)
    level = 520 + 260 * REGION_EFFECT + g.normal(0, 18, REGIONS)
    common = 0.9 * t + 22 * np.sin(2 * np.pi * t / 52)
    drift = np.zeros((REGIONS, weeks))
    if not parallel:
        speed = np.select([label == "early", label == "mid", label == "late"], [0.9, 0.55, 0.25], 0.0)
        drift = speed[:, None] * t
    noise = np.zeros((REGIONS, weeks))
    e = g.normal(0, 7, (REGIONS, weeks))
    noise[:, 0] = e[:, 0] / np.sqrt(1 - 0.5 ** 2)
    for k in range(1, weeks):
        noise[:, k] = 0.5 * noise[:, k - 1] + e[:, k]  # 同一區前後週相關
    since = np.where(start[:, None] > 0, t - start[:, None], -1)  # 上線第幾週，0 起算；沒上線為負
    on = (start[:, None] > 0) & (since >= 0)
    size = np.select([label == "early", label == "mid", label == "late"], [34, 22, 12], 0)[:, None]
    eff = np.where(on, 12.0 if homogeneous else size * (1 - np.exp(-(since + 1) / 8)), 0.0)
    y = level[:, None] + common + drift + noise + eff
    rows = dict(region=np.repeat(np.arange(REGIONS), weeks), week=np.tile(t, REGIONS), cohort=np.repeat(label, weeks),
                start=np.repeat(start, weeks), on=on.ravel().astype(int), y=y.ravel().round(1))
    by_since = {int(k): float(eff[on & (since == k)].mean()) for k in (0, 4, 8, 12)}
    truth = Truth("分批上線", pd.DataFrame(dict(region=rows["region"], week=rows["week"], effect=eff.ravel())),
                  ATT=eff[on].mean(), by_weeks_since=by_since,
                  by_cohort={c: float(eff[(label == c)[:, None] & on].mean()) for c in ("early", "mid", "late")})
    return pd.DataFrame(rows), truth


def one_region(weeks=80, start=56, seed=5):
    """只在一個營運區試辦「深夜外送」（合成控制）。y＝該區每週 20:00 以後的單數（百單）。r0 是試辦區。"""
    g = np.random.default_rng(seed)
    donors, t = 24, np.arange(weeks)
    f = np.vstack([0.06 * t, 2.2 * np.sin(2 * np.pi * t / 52), np.cumsum(g.normal(0, 0.45, weeks))])  # 三股共同趨勢
    load = g.uniform([0.4, 0.3, 0.2], [1.6, 1.5, 1.4], (donors, 3))
    level = g.uniform(14, 34, donors)
    w = np.zeros(donors)
    w[[2, 9, 17]] = [0.5, 0.3, 0.2]  # 試辦區其實像這三區的混合
    level, load = np.r_[w @ level, level], np.vstack([w @ load, load])
    y = level[:, None] + load @ f + g.normal(0, 0.35, (donors + 1, weeks))
    eff = np.where(t >= start, 2.4 * (1 - np.exp(-(t - start + 1) / 5)), 0)
    y[0] += eff
    df = pd.DataFrame(y.T.round(2), columns=[f"r{i}" for i in range(donors + 1)])
    df.insert(0, "week", t)
    return df, Truth("深夜外送試辦", None, start=start, mean_effect=eff[start:].mean(), last_effect=eff[-1])


def fee_change(weeks=120, change=80, rival_exit=False, seed=6):
    """全台同一週把外送費從 NT$45 降到 39（中斷時間序列）。y＝全台每週單數（千單）。
    rival_exit=True：對手剛好同一週退出市場，另外帶來 14 千單。"""
    g = np.random.default_rng(seed)
    t = np.arange(weeks)
    e, noise = g.normal(0, 3.2, weeks), np.zeros(weeks)
    noise[0] = e[0]
    for k in range(1, weeks):
        noise[k] = 0.55 * noise[k - 1] + e[k]
    after = (t >= change).astype(float)
    eff = after * (9.0 + 0.10 * (t - change))
    rival = after * (14.0 if rival_exit else 0.0)
    y = 310 + 0.35 * t + 12 * np.sin(2 * np.pi * t / 52) + 5 * np.cos(4 * np.pi * t / 52) + noise + eff + rival
    df = pd.DataFrame(dict(week=t, after=after.astype(int), y=y.round(1)))
    return df, Truth("降外送費", None, level=9.0, slope=0.10, mean_effect=eff[change:].mean(), rival=14.0 if rival_exit else 0.0)


def card_churn(n=6_000, months=18, seed=8):
    """免運卡的訂閱期（存活分析）。每人在 18 個月內某天開始訂，資料截止時還沒退的叫右設限。
    months_seen：看到幾個月；cancelled：1＝真的退訂，0＝還在訂（設限）。"""
    g = np.random.default_rng(seed)
    joined = g.uniform(0, months, n)
    invite = (g.random(n) < np.where(joined > months / 2, 0.65, 0.35)).astype(int)  # 後期多半是首月 1 元拉來的
    pre = g.poisson(np.exp(0.8 + 0.6 * g.normal(size=n)))
    hr = np.exp(np.log(1.6) * invite - 0.08 * pre)
    shape, scale = 0.80, 14.0  # shape < 1：越早期越容易退
    life = scale * (g.exponential(size=n) / hr) ** (1 / shape)
    seen = np.minimum(life, months - joined)
    df = pd.DataFrame(dict(user=np.arange(n), joined=joined.round(2), invite=invite, orders_pre=pre,
                           months_seen=np.maximum(seen, 0.01).round(2), cancelled=(life <= months - joined).astype(int)))
    s = lambda m: float(np.mean(np.exp(-hr * (m / scale) ** shape)))
    return df, Truth("免運卡退訂", pd.DataFrame(dict(life=life)), hr_invite=1.6, hr_per_order=float(np.exp(-0.08)),
                     survival={m: s(m) for m in (1, 3, 6, 12)}, median=float(np.median(life)))


def shops(m=800, seed=9):
    """800 家店的遲到單。單量差很多，最少的店只有幾單（層級模型）。"""
    g = np.random.default_rng(seed)
    region = g.integers(0, REGIONS, m)
    reg = g.normal(0, 0.35, REGIONS)
    p = expit(-2.0 + reg[region] + g.normal(0, 0.45, m))
    n = np.maximum(3, g.lognormal(np.log(45), 1.2, m)).astype(int)
    df = pd.DataFrame(dict(shop=np.arange(m), region=region, orders=n, late=g.binomial(n, p)))
    return df, Truth("店家遲到率", pd.DataFrame(dict(p=p)), mean_p=p.mean(), sd_logit_region=0.35, sd_logit_shop=0.45,
                     worst10=set(np.argsort(-p)[:10].tolist()))


def checkout_ab(n=40_000, effect=1.0, drop=0.0, days=14, seed=10):
    """「一頁結帳」A/B 測試，以使用者隨機分組，一人一列。
    effect=0 就是 A/A。drop：新版在舊手機當掉，舊手機的新版使用者有這個比例整筆消失（樣本比例不符）。
    sessions 是打開結帳頁的次數，orders 是結帳成功次數，同一人的每次結帳並不獨立。"""
    g = np.random.default_rng(seed)
    df, need, lam = _people(g, n)
    old_phone, new_user = (g.random(n) < 0.18).astype(int), (df.tenure.to_numpy() <= 4).astype(int)
    skill = 0.9 * g.normal(size=n)  # 這個人結帳順不順，前後一致
    p0 = expit(0.55 + skill - 0.55 * old_phone - 0.35 * new_user)
    lift = effect * (0.09 + 0.22 * new_user - 0.17 * old_phone)  # 對數勝算：新用戶獲益最多，舊手機反而變差
    p1 = expit(0.55 + skill - 0.55 * old_phone - 0.35 * new_user + lift)
    s_pre, s = g.poisson(1.5 * lam), 1 + g.poisson(0.75 * lam)
    arm = g.integers(0, 2, n)
    orders_pre = g.binomial(s_pre, p0)
    orders = g.binomial(s, np.where(arm == 1, p1, p0))
    taste = g.normal(size=n)  # 這個人習慣點多貴
    price = lambda k: np.where(k > 0, k * np.exp(np.log(230) + 0.35 * taste + 0.45 * g.normal(size=n) / np.sqrt(np.maximum(k, 1))), 0).round(0)
    out = pd.DataFrame(dict(user=df.user, arm=arm, day=np.minimum(g.exponential(4.5, n).astype(int), days - 1), new_user=new_user,
                            old_phone=old_phone, sessions_pre=s_pre, orders_pre=orders_pre, spend_pre=price(orders_pre),
                            sessions=s, orders=orders, spend=price(orders)))
    d = lambda m: float((s * (p1 - p0))[m].sum() / s[m].sum())
    every = np.ones(n, bool)

    def spend_lift():  # 對「這個人結帳成功幾次」取期望值，再乘上那麼多單的期望金額
        k = np.arange(1, s.max() + 1)
        gap = stats.binom.pmf(k, s[:, None], p1[:, None]) - stats.binom.pmf(k, s[:, None], p0[:, None])
        return float((gap @ (k * 230 * np.exp(0.45 ** 2 / 2 / k)) * np.exp(0.35 * taste)).mean())

    truth = Truth("一頁結帳", pd.DataFrame(dict(p0=p0, p1=p1)), conversion_lift=d(every), orders_per_user=float((s * (p1 - p0)).mean()),
                  spend_per_user=spend_lift,
                  by_segment={"新用戶": d(new_user == 1), "老用戶": d(new_user == 0), "舊手機": d(old_phone == 1), "新手機": d(old_phone == 0)})
    keep = ~((arm == 1) & (old_phone == 1) & (g.random(n) < drop))
    return out[keep].reset_index(drop=True), truth


def dispatch(design="user", block=4, days=14, regions=REGIONS, seed=11):
    """「併單派送」：一位外送員一次帶兩單。新法每單只用 0.72 份人力，但自己這單要多繞 1.5 分鐘。
    同一區的訂單搶同一批外送員，省下的人力大家一起受惠，所以拿單來分組會看錯方向。
    design："user" 每單各自隨機；"switchback" 每 block 個半小時整區一起換；"all_new"、"all_old" 全用同一種。
    回傳每區每個半小時一列；minutes_new／minutes_old 是該格兩種訂單的平均送達分鐘。"""
    g = np.random.default_rng(seed)
    T, cells = 24, regions * days  # 每天 10:00–22:00，24 個半小時
    hour = 10 + np.arange(T) / 2
    curve = 26 + 30 * np.exp(-((hour - 12.2) / 0.9) ** 2) + 36 * np.exp(-((hour - 18.4) / 1.2) ** 2)
    demand = g.poisson(curve * np.exp(np.tile(REGION_EFFECT[:regions], days) - 0.03)[:, None], (cells, T))
    crew = 45.0 * np.exp(np.tile(REGION_EFFECT[:regions], days))
    wobble = g.normal(0, 1.2, (cells, T))
    if design == "user":
        new = g.binomial(demand, 0.5)
    elif design == "switchback":
        new = np.repeat(g.integers(0, 2, (cells, -(-T // block))), block, axis=1)[:, :T] * demand
    elif design in ("all_new", "all_old"):
        new = demand * (design == "all_new")
    else:
        raise ValueError(design)
    queue, wait = np.zeros(cells), np.zeros((cells, T))
    for k in range(T):  # 做不完的工作量留到下一格：這就是上一格影響下一格的原因
        queue = np.maximum(0, queue + demand[:, k] - 0.28 * new[:, k] - crew)
        wait[:, k] = 30 * queue / crew
    old_min = 28 + wait + wobble
    df = pd.DataFrame(dict(region=np.repeat(np.tile(np.arange(regions), days), T), day=np.repeat(np.repeat(np.arange(days), regions), T),
                           slot=np.tile(np.arange(T), cells), orders=demand.ravel(), orders_new=new.ravel(),
                           minutes_old=old_min.ravel().round(2), minutes_new=(old_min + 1.5).ravel().round(2)))
    df["minutes"] = ((df.orders_new * df.minutes_new + (df.orders - df.orders_new) * df.minutes_old) / df.orders.clip(lower=1)).round(2)
    if design in ("all_new", "all_old"):
        return df, None
    m = {k: dispatch(k, days=days, regions=regions, seed=seed)[0] for k in ("all_new", "all_old")}
    avg = {k: float((v.minutes * v.orders).sum() / v.orders.sum()) for k, v in m.items()}
    return df, Truth("併單派送", None, total_effect=avg["all_new"] - avg["all_old"], direct_only=1.5, **avg)


def coupon_longterm(n=40_000, weeks=26, leak=0.0, boost=0.18, novelty=0.30, seed=12):
    """「連續三週八折券」實驗（長期效果）。新鮮感很快消退；真正留下來的靠前四週養成的習慣。
    habit 是前四週有點單的天數（代理指標），boost 決定券養成多少習慣，novelty 是第一週的新鮮感。
    leak<0：券還會讓人不願付原價，不經過 habit 直接減少後來的單。"""
    g = np.random.default_rng(seed)
    df, need, lam = _people(g, n)
    arm = g.integers(0, 2, n)
    w = np.arange(1, weeks + 1)
    base = lam / 4
    habit0 = g.binomial(28, np.clip(0.035 * lam, 0, 0.6))
    habit = habit0 + g.binomial(3, boost, n) * arm
    fresh = novelty * np.exp(-(w - 1) / 2.0)
    rate = base[:, None] + 0.030 * (habit - 28 * np.clip(0.035 * lam, 0, 0.6))[:, None] + arm[:, None] * (fresh + np.where(w > 4, leak, 0.0))
    y = g.poisson(np.clip(rate, 0.01, None))
    out = pd.DataFrame(dict(user=df.user, arm=arm, orders_pre=df.orders_pre, habit=habit, early=y[:, :4].sum(1), late=y[:, 4:].sum(1)))
    weekly = pd.DataFrame({f"w{k}": y[:, k - 1] for k in w})
    late = (weeks - 4) * (0.030 * 3 * boost + leak) + fresh[4:].sum()
    return pd.concat([out, weekly], axis=1), Truth("八折券長期效果", None, early=float(fresh[:4].sum() + 4 * 0.030 * 3 * boost), late=float(late))


def many_metrics(n=5_000, m=20, real=3, size=0.08, seed=13):
    """一次實驗看 m 個指標，只有 real 個真的有變（標準化效果 size）。回傳每個指標的 z 值與 p 值。"""
    g = np.random.default_rng(seed)
    hit = np.zeros(m, bool)
    hit[g.choice(m, real, replace=False)] = True
    z = g.normal(np.where(hit, size * np.sqrt(n / 2), 0), 1)
    df = pd.DataFrame(dict(metric=[f"M{i + 1:02d}" for i in range(m)], z=z.round(3), p=2 * stats.norm.sf(np.abs(z))))
    return df, Truth("二十個指標", None, real=[f"M{i + 1:02d}" for i in np.flatnonzero(hit)])


CATALOG = dict(card_observational=card_observational, card_invite=card_invite, points_gift=points_gift, rollout=rollout,
               one_region=one_region, fee_change=fee_change, card_churn=card_churn, shops=shops, checkout_ab=checkout_ab,
               dispatch=dispatch, coupon_longterm=coupon_longterm, many_metrics=many_metrics)
