"""估計式。回傳值多半是 Est(est, se, lo, hi, p)。每一支都在 tests/check_est.py 對過答案。

各章會先自己推導、自己寫一次，再拿這裡的版本核對；後面的章節直接匯入。
"""
from typing import NamedTuple

import numpy as np
from scipy import integrate, optimize, stats


class Est(NamedTuple):
    est: float
    se: float
    lo: float
    hi: float
    p: float

    def __str__(self):
        return f"{self.est:+.3f}（95% 區間 {self.lo:+.3f}～{self.hi:+.3f}，p={self.p:.2g}）"


def wrap(est, se, df=np.inf, level=0.95):
    """估計值＋標準誤 → 區間與雙尾 p 值。df 有限時用 t 分布。"""
    d = stats.t(df) if np.isfinite(df) else stats.norm
    q = d.ppf(0.5 + level / 2)
    return Est(float(est), float(se), float(est - q * se), float(est + q * se), float(2 * d.sf(abs(est / se))) if se > 0 else float("nan"))


# ── 平均與比例 ────────────────────────────────────────────────
def mean(x, level=0.95):
    x = np.asarray(x, float)
    return wrap(x.mean(), x.std(ddof=1) / np.sqrt(len(x)), len(x) - 1, level)


def diff(a, b, level=0.95):
    """b 平均 − a 平均（Welch，不假設兩組變異相等）。a 是對照組。"""
    a, b = np.asarray(a, float), np.asarray(b, float)
    va, vb = a.var(ddof=1) / len(a), b.var(ddof=1) / len(b)
    df = (va + vb) ** 2 / (va ** 2 / (len(a) - 1) + vb ** 2 / (len(b) - 1))
    return wrap(b.mean() - a.mean(), np.sqrt(va + vb), df, level)


def wilson(k, n, level=0.95):
    """單一比例的 Wilson 區間，回傳 (下界, 上界)。"""
    z = stats.norm.ppf(0.5 + level / 2)
    mid, half = (k + z * z / 2) / (n + z * z), z / (n + z * z) * np.sqrt(k * (n - k) / n + z * z / 4)
    return mid - half, mid + half


def diff_prop(k1, n1, k2, n2, level=0.95):
    """第二組比例 − 第一組比例。區間用 Newcombe（由兩個 Wilson 合成），p 值用合併比例的 z 檢定。"""
    p1, p2 = k1 / n1, k2 / n2
    (l1, u1), (l2, u2) = wilson(k1, n1, level), wilson(k2, n2, level)
    d, pool = p2 - p1, (k1 + k2) / (n1 + n2)
    se0 = np.sqrt(pool * (1 - pool) * (1 / n1 + 1 / n2))
    return Est(d, float(np.sqrt(p1 * (1 - p1) / n1 + p2 * (1 - p2) / n2)), float(d - np.hypot(p2 - l2, u1 - p1)),
               float(d + np.hypot(u2 - p2, p1 - l1)), float(2 * stats.norm.sf(abs(d) / se0)))


def ratio(num, den):
    """整體比值 Σnum/Σden 與它的 delta method 標準誤；一列是一個分派單位（通常是使用者）。"""
    num, den = np.asarray(num, float), np.asarray(den, float)
    r, n = num.sum() / den.sum(), len(num)
    return r, np.sqrt(np.sum((num - r * den) ** 2) / (n - 1) * n) / den.sum()


def diff_ratio(num1, den1, num2, den2, level=0.95):
    (r1, s1), (r2, s2) = ratio(num1, den1), ratio(num2, den2)
    return wrap(r2 - r1, np.hypot(s1, s2), level=level)


# ── 重抽樣 ────────────────────────────────────────────────────
def boot(x, stat=np.mean, reps=2000, seed=0, level=0.95, cells=8_000_000):
    """百分位自助法。stat 要接受 axis=-1。回傳 (下界, 上界, 所有重抽結果)。"""
    x, g = np.asarray(x, float), np.random.default_rng(seed)
    out, step, left = [], max(1, cells // len(x)), reps
    while left > 0:
        r = min(step, left)
        out.append(stat(x[g.integers(0, len(x), (r, len(x)))], axis=-1))
        left -= r
    d = np.concatenate(out)
    lo, hi = np.quantile(d, [0.5 - level / 2, 0.5 + level / 2])
    return float(lo), float(hi), d


def boot_ratio(num, den, reps=2000, seed=0):
    """以列（使用者、租戶、營運區）為單位重抽 Σnum/Σden。用多項式次數，不必真的複製資料。"""
    num, den, g = np.asarray(num, float), np.asarray(den, float), np.random.default_rng(seed)
    n, out, left, step = len(num), [], reps, max(1, 8_000_000 // len(num))
    while left > 0:
        w = g.multinomial(n, np.full(n, 1 / n), min(step, left))
        out.append((w @ num) / (w @ den))
        left -= step
    return np.concatenate(out)


def permute(a, b, reps=5000, seed=0):
    """平均差的排列檢定，雙尾 p 值（分子分母都加一，p 不會是 0）。"""
    a, b, g = np.asarray(a, float), np.asarray(b, float), np.random.default_rng(seed)
    x, obs = np.r_[a, b], abs(np.mean(b) - np.mean(a))
    hits = sum(abs(p[len(a):].mean() - p[:len(a)].mean()) >= obs - 1e-12 for p in (g.permutation(x) for _ in range(reps)))
    return (hits + 1) / (reps + 1)


# ── 樣本數與多重比較 ──────────────────────────────────────────
def n_per_arm(delta, sd, alpha=0.05, power=0.8):
    """兩組平均比較，每組要幾個單位（常態近似）。比例指標的 sd 用 sqrt(p(1-p))。"""
    return int(np.ceil(2 * ((stats.norm.ppf(1 - alpha / 2) + stats.norm.ppf(power)) * sd / delta) ** 2))


def mde(n, sd, alpha=0.05, power=0.8):
    """每組 n 個單位時，有 power 的機會看得出來的最小差距。"""
    return (stats.norm.ppf(1 - alpha / 2) + stats.norm.ppf(power)) * sd * np.sqrt(2 / n)


def power(delta, n, sd, alpha=0.05):
    z, d = stats.norm.ppf(1 - alpha / 2), delta / (sd * np.sqrt(2 / n))
    return float(stats.norm.sf(z - d) + stats.norm.cdf(-z - d))


def holm(p):
    """Holm 校正後的 p 值（控制至少一個誤報的機率）。"""
    p = np.asarray(p, float)
    o, m = np.argsort(p), len(p)
    out = np.empty(m)
    out[o] = np.minimum(1, np.maximum.accumulate(p[o] * (m - np.arange(m))))
    return out


def bh(p):
    """Benjamini–Hochberg 校正後的 p 值（控制錯誤發現率）。"""
    p = np.asarray(p, float)
    o, m = np.argsort(p), len(p)
    out = np.empty(m)
    out[o] = np.minimum(1, np.minimum.accumulate((p[o] * m / np.arange(1, m + 1))[::-1])[::-1])
    return out


def srm(counts, ratio=None):
    """樣本比例不符：卡方適合度檢定的 p 值。"""
    c = np.asarray(counts, float)
    r = np.full(len(c), 1 / len(c)) if ratio is None else np.asarray(ratio, float) / np.sum(ratio)
    return float(stats.chisquare(c, c.sum() * r).pvalue)


# ── 變異縮減與序貫 ────────────────────────────────────────────
def cuped(y, x, arm):
    """用實驗前的 x 扣掉可預測的部分。回傳 (Est, 變異縮減比例)。theta 用兩組合併估。"""
    y, x, arm = np.asarray(y, float), np.asarray(x, float), np.asarray(arm)
    theta = np.cov(y, x)[0, 1] / x.var(ddof=1)
    adj = y - theta * (x - x.mean())
    return diff(adj[arm == 0], adj[arm == 1]), 1 - adj.var() / y.var()


def always_valid(est, se, tau, level=0.95):
    """常態混合的信賴序列（mSPRT）：任何時候看都成立的區間半徑。tau 是事先猜的效果大小。est、se 可為陣列。"""
    se = np.asarray(se, float)
    v, a = se ** 2, 1 - level
    r = np.sqrt(v * (v + tau ** 2) / tau ** 2 * (np.log((v + tau ** 2) / v) - 2 * np.log(a)))
    return np.asarray(est) - r, np.asarray(est) + r


def crossing(t, c, grid=1201):
    """沒有效果時，在資訊比例 t 的各次檢查用門檻 c，到最後為止曾經越界的機率（逐次數值積分）。"""
    x = dens = None
    for k, tk in enumerate(t):
        new = np.linspace(-c[k] * np.sqrt(tk), c[k] * np.sqrt(tk), grid)  # 還沒越界的範圍
        if k == 0:
            dens = stats.norm.pdf(new, 0, np.sqrt(tk))
        else:
            move = stats.norm.pdf(new[:, None] - x, 0, np.sqrt(tk - t[k - 1]))
            dens = integrate.simpson(dens * move, x=x, axis=1)
        x = new
    return float(1 - integrate.simpson(dens, x=x))


def gs_bounds(info, alpha=0.05, shape="obf"):
    """群組序貫的 |z| 門檻。info 是每次檢查時的資訊比例（最後一個是 1）。
    shape："obf"、"pocock" 是經典邊界；"spend" 是 Lan–DeMets 的 O'Brien–Fleming 型 alpha 花費。"""
    t = np.asarray(info, float)
    if shape == "spend":
        want, c = 2 * stats.norm.sf(stats.norm.ppf(1 - alpha / 2) / np.sqrt(t)), []
        for k in range(len(t)):
            c.append(optimize.brentq(lambda v: crossing(t[:k + 1], c + [v]) - want[k], 0.5, 9))
        return np.array(c)
    base = 1 / np.sqrt(t) if shape == "obf" else np.ones(len(t))
    return optimize.brentq(lambda v: crossing(t, v * base) - alpha, 1, 6) * base


# ── 迴歸 ──────────────────────────────────────────────────────
class Fit(NamedTuple):
    b: np.ndarray
    se: np.ndarray
    V: np.ndarray
    resid: np.ndarray
    df: float

    def at(self, j, level=0.95):
        return wrap(self.b[j], self.se[j], self.df, level)


def _sandwich(X, u, bread, se, groups):
    """HC1，或以 groups 聚類的 CR1（與 statsmodels、Stata 相同的小樣本修正）。"""
    n, k = X.shape
    if groups is None:
        return bread @ ((X * (u ** 2)[:, None]).T @ X) @ bread * n / (n - k), n - k
    _, g = np.unique(groups, return_inverse=True)
    G = g.max() + 1
    s = np.stack([np.bincount(g, X[:, j] * u, G) for j in range(k)], axis=1)
    return bread @ (s.T @ s) @ bread * G / (G - 1) * (n - 1) / (n - k), G - 1


def ols(y, X, se="hc1", groups=None, w=None):
    """最小平方法。X 要自己放常數欄。se："iid"、"hc1"；給 groups 就用聚類標準誤。w 是權重。"""
    y, X = np.asarray(y, float), np.asarray(X, float)
    sw = np.ones(len(y)) if w is None else np.sqrt(np.asarray(w, float))
    Xw, yw = X * sw[:, None], y * sw
    bread = np.linalg.inv(Xw.T @ Xw)
    b = bread @ (Xw.T @ yw)
    u, (n, k) = yw - Xw @ b, X.shape
    V, df = (bread * (u @ u) / (n - k), n - k) if se == "iid" and groups is None else _sandwich(Xw, u, bread, se, groups)
    return Fit(b, np.sqrt(np.diag(V)), V, y - X @ b, df)


def logit(y, X, w=None, tol=1e-10):
    """邏輯迴歸，用牛頓法（IRLS）解。"""
    y, X = np.asarray(y, float), np.asarray(X, float)
    w, b = np.ones(len(y)) if w is None else np.asarray(w, float), np.zeros(X.shape[1])
    for _ in range(100):
        p = 1 / (1 + np.exp(-(X @ b)))
        H = np.linalg.inv((X * (w * p * (1 - p))[:, None]).T @ X)
        step = H @ (X.T @ (w * (y - p)))
        b = b + step
        if np.abs(step).max() < tol:
            break
    else:
        raise RuntimeError("邏輯迴歸沒有收斂，檢查是否有欄位能完美分開 0 和 1")
    return Fit(b, np.sqrt(np.diag(H)), H, y - 1 / (1 + np.exp(-(X @ b))), np.inf)


def newey_west(y, X, lags):
    """自相關與異質變異都穩健的標準誤（Bartlett 權重，不做小樣本修正）。"""
    y, X = np.asarray(y, float), np.asarray(X, float)
    bread = np.linalg.inv(X.T @ X)
    b = bread @ (X.T @ y)
    s = X * (y - X @ b)[:, None]
    S = s.T @ s
    for k in range(1, lags + 1):
        G = s[k:].T @ s[:-k]
        S += (1 - k / (lags + 1)) * (G + G.T)
    V = bread @ S @ bread
    return Fit(b, np.sqrt(np.diag(V)), V, y - X @ b, np.inf)


def dummies(v, drop=True):
    lev = np.unique(v)
    return (np.asarray(v)[:, None] == lev[int(drop):]).astype(float)


# ── 觀察資料的因果估計 ────────────────────────────────────────
def iv(y, d, z, X=None, groups=None):
    """兩階段最小平方法，單一處理 d、單一工具 z。回傳 (Est, 第一階段 F)。"""
    y, d, z = (np.asarray(v, float) for v in (y, d, z))
    C = np.ones((len(y), 1)) if X is None else np.column_stack([np.ones(len(y)), X])
    first = ols(d, np.column_stack([z, C]), groups=groups)
    Z = np.column_stack([z, C])
    D = np.column_stack([d, C])
    P = Z @ np.linalg.solve(Z.T @ Z, Z.T @ D)
    bread = np.linalg.inv(P.T @ P)
    b = bread @ (P.T @ y)
    V, df = _sandwich(P, y - D @ b, bread, "hc1", groups)
    return wrap(b[0], np.sqrt(V[0, 0]), df), (first.b[0] / first.se[0]) ** 2


def match(y, t, x, k=1):
    """以 x（可多欄）做最近 k 鄰配對，估 ATT（可重複使用對照）。每欄先除以標準差。
    標準誤沒有算：配對估計式的一般自助法不成立，要另外處理。"""
    from scipy.spatial import cKDTree
    y, t, x = np.asarray(y, float), np.asarray(t).astype(bool), np.asarray(x, float).reshape(len(y), -1)
    x = x / x.std(axis=0)
    _, j = cKDTree(x[~t]).query(x[t], k=k)
    return float((y[t] - y[~t][j].reshape(t.sum(), -1).mean(axis=1)).mean())


def ipw(y, t, e, target="ATE"):
    """傾向分數加權（Hájek：權重加總為一）。標準誤把 e 當已知，通常略為保守。"""
    y, t, e = np.asarray(y, float), np.asarray(t, float), np.asarray(e, float)
    w1, w0 = (t / e, (1 - t) / (1 - e)) if target == "ATE" else (t, (1 - t) * e / (1 - e))
    m1, m0 = (w1 @ y) / w1.sum(), (w0 @ y) / w0.sum()
    psi = w1 * (y - m1) / w1.mean() - w0 * (y - m0) / w0.mean()
    return wrap(m1 - m0, psi.std(ddof=1) / np.sqrt(len(y)))


def aipw(y, t, e, m1, m0):
    """雙重穩健估計（ATE）：傾向分數 e 或結果模型 m1、m0 有一個對就好。"""
    y, t = np.asarray(y, float), np.asarray(t, float)
    psi = m1 - m0 + t * (y - m1) / e - (1 - t) * (y - m0) / (1 - e)
    return wrap(psi.mean(), psi.std(ddof=1) / np.sqrt(len(y)))


def smd(x, t, w=None):
    """標準化平均差：兩組某一欄差幾個標準差（分母固定用未加權的合併標準差）。"""
    x, t = np.asarray(x, float), np.asarray(t).astype(bool)
    w = np.ones(len(x)) if w is None else np.asarray(w, float)
    sd = np.sqrt((x[t].var(ddof=1) + x[~t].var(ddof=1)) / 2)
    return float((np.average(x[t], weights=w[t]) - np.average(x[~t], weights=w[~t])) / sd)


def twfe(y, d, unit, time):
    """雙向固定效果迴歸（平衡面板），標準誤以 unit 聚類。"""
    Y, D, u = _wide(y, unit, time), _wide(d, unit, time), np.unique(unit)
    within = lambda M: M - M.mean(1, keepdims=True) - M.mean(0, keepdims=True) + M.mean()
    yd, dd = within(Y), within(D)
    b, G = (dd * yd).sum() / (dd ** 2).sum(), len(u)
    s, (n, k) = (dd * (yd - b * dd)).sum(1), (Y.size, 1 + Y.shape[1])  # 個體效果被聚類吸收，不計入 k
    V = (s @ s) / (dd ** 2).sum() ** 2 * G / (G - 1) * (n - 1) / (n - k)
    return wrap(b, np.sqrt(V), G - 1)


def _wide(v, unit, time):
    u, i = np.unique(unit, return_inverse=True)
    t, j = np.unique(time, return_inverse=True)
    M = np.full((len(u), len(t)), np.nan)
    M[i, j] = np.asarray(v, float)
    if np.isnan(M).any():
        raise ValueError("面板有缺格")
    return M


def att_gt(y, unit, time, start, compare="notyet"):
    """分批採用的 DiD（Callaway–Sant'Anna 不加共變數的版本）。start＝0 代表從未採用。
    回傳 (cohort, time, ATT) 的清單；基期是採用前一期。compare："never" 或 "notyet"。"""
    Y, S = _wide(y, unit, time), _wide(start, unit, time)[:, 0]
    ts, out = np.unique(time), []
    for g in np.unique(S[S > 0]):
        base = int(np.flatnonzero(ts == g)[0]) - 1
        for j in range(len(ts)):
            c = (S == 0) if compare == "never" else (S == 0) | (S > max(ts[j], g - 1))
            c &= S != g
            if j != base and c.any():
                out.append((int(g), int(ts[j]), float((Y[S == g, j] - Y[S == g, base]).mean() - (Y[c, j] - Y[c, base]).mean())))
    return out


def rdd(y, x, cut, h, d=None):
    """斷點迴歸：兩側各配一條三角核加權直線，量在 cut 的跳躍。給 d（實際處理）就是模糊斷點。"""
    y, x = np.asarray(y, float), np.asarray(x, float) - cut
    m = np.abs(x) < h
    X = lambda q: np.column_stack([q, np.ones(m.sum()), x[m], x[m] * (x[m] >= 0)])
    over, w = (x[m] >= 0).astype(float), 1 - np.abs(x[m]) / h
    if d is None:
        f = ols(y[m], X(over), w=w)
        return wrap(f.b[0], f.se[0])
    sw = np.sqrt(w)
    Z, D, yy = X(over) * sw[:, None], X(np.asarray(d, float)[m]) * sw[:, None], y[m] * sw
    P = Z @ np.linalg.solve(Z.T @ Z, Z.T @ D)
    bread = np.linalg.inv(P.T @ P)
    b = bread @ (P.T @ yy)
    V, _ = _sandwich(P, yy - D @ b, bread, "hc1", None)
    return wrap(b[0], np.sqrt(V[0, 0]))


def synth(target, donors):
    """合成控制的權重：非負、加總為一，讓 donors @ w 在事前期間最接近 target。donors 是 (期數, 區數)。"""
    A, b, J = np.asarray(donors, float), np.asarray(target, float), np.shape(donors)[1]
    big = 1e3 * np.abs(A).max()  # 把「加總為一」當成一條很重的方程式，交給非負最小平方法
    w, _ = optimize.nnls(np.vstack([A, big * np.ones(J)]), np.r_[b, big])
    return w / w.sum()


# ── 存活分析 ──────────────────────────────────────────────────
def km(t, event):
    """Kaplan–Meier。回傳 (事件時間, 存活率, Greenwood 標準誤)。"""
    t, event = np.asarray(t, float), np.asarray(event).astype(bool)
    times, d = np.unique(t[event], return_counts=True)
    n = len(t) - np.searchsorted(np.sort(t), times, "left")
    s = np.cumprod(1 - d / n)
    with np.errstate(divide="ignore", invalid="ignore"):
        return times, s, s * np.sqrt(np.cumsum(d / (n * (n - d))))


def cox(t, event, X, tol=1e-9):
    """Cox 比例風險模型（Breslow 處理同時事件）。回傳 Fit；exp(b) 是風險比。"""
    t, event, X = np.asarray(t, float), np.asarray(event).astype(float), np.asarray(X, float).reshape(len(t), -1)
    o = np.argsort(-t, kind="stable")
    t, event, X = t[o], event[o], X[o]
    last = np.searchsorted(-t, -t, "right") - 1  # 風險集合：觀察時間 ≥ 自己的人，含同時者
    b = np.zeros(X.shape[1])
    for _ in range(50):
        r = np.exp(X @ b)
        s0, s1 = np.cumsum(r)[last], np.cumsum(r[:, None] * X, axis=0)[last]
        s2 = np.cumsum(r[:, None, None] * X[:, :, None] * X[:, None, :], axis=0)[last]
        m = s1 / s0[:, None]
        H = np.linalg.inv((event[:, None, None] * (s2 / s0[:, None, None] - m[:, :, None] * m[:, None, :])).sum(0))
        step = H @ (event[:, None] * (X - m)).sum(0)
        b = b + step
        if np.abs(step).max() < tol:
            return Fit(b, np.sqrt(np.diag(H)), H, None, np.inf)
    raise RuntimeError("Cox 模型沒有收斂")


# ── 收縮與敏感度 ──────────────────────────────────────────────
def beta_binom(k, n):
    """經驗貝氏：用全部店家估一個 Beta(a, b)，再收縮每一家。回傳 (a, b, 每家的後驗平均)。"""
    from scipy.special import betaln
    k, n = np.asarray(k, float), np.asarray(n, float)
    f = lambda q: -np.sum(betaln(k + np.exp(q[0]), n - k + np.exp(q[1])) - betaln(np.exp(q[0]), np.exp(q[1])))
    p = k.sum() / n.sum()
    a, b = np.exp(optimize.minimize(f, np.log([20 * p, 20 * (1 - p)]), method="Nelder-Mead", options=dict(xatol=1e-8, fatol=1e-8, maxiter=4000)).x)
    return a, b, (k + a) / (n + a + b)


def e_value(rr):
    """E-value：看不見的混淆要和處理、結果各有多強（風險比），才能把觀察到的 rr 全部解釋掉。"""
    rr = rr if rr >= 1 else 1 / rr
    return rr + np.sqrt(rr * (rr - 1))


def robustness(t, df, q=1.0):
    """Cinelli–Hazlett 穩健值：遺漏變數要各解釋掉處理與結果殘差變異的多少比例，才會讓估計值縮掉 q 成。"""
    f = q * abs(t) / np.sqrt(df)
    return 0.5 * (np.sqrt(f ** 4 + 4 * f ** 2) - f ** 2)


def ovb_bias(se, df, r2_yu, r2_du):
    """遺漏變數造成的偏誤大小：r2_yu、r2_du 是它對結果、處理的偏 R²。"""
    return se * np.sqrt(df) * np.sqrt(r2_yu * r2_du / (1 - r2_du))
