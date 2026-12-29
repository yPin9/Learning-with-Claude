"""價格研究：van Westendorp 四問、Newton–Miller–Smith 延伸、聯合分析的多項羅吉特。"""
import numpy as np
from scipy.optimize import minimize
from .data import load

Q = ["too_cheap", "cheap", "expensive", "too_expensive"]


def psm_clean(df):
    """丟掉順序矛盾的答卷（便宜 > 貴這類）。回傳 (乾淨的, 丟掉幾份)。"""
    ok = (df.too_cheap <= df.cheap) & (df.cheap < df.expensive) & (df.expensive <= df.too_expensive)
    return df[ok], int((~ok).sum())


def psm(df, grid=None):
    """四條累積曲線與四個交點。opp＝太便宜×太貴、ipp＝便宜×貴、pmc／pme＝可接受範圍下緣／上緣。
    這是本課採用的常見畫法；不同書的命名與交點定義略有出入。"""
    if len(df) == 0: raise ValueError("沒有答卷")
    g = np.arange(100, 4001, 5) if grid is None else grid
    down = lambda c: (df[c].to_numpy()[:, None] >= g).mean(0)      # 覺得便宜／太便宜的比例，價格越高越少
    up = lambda c: (df[c].to_numpy()[:, None] <= g).mean(0)
    tc, ch, ex, te = down("too_cheap"), down("cheap"), up("expensive"), up("too_expensive")
    cross = lambda a, b: float(g[np.argmax(b >= a)])                # b 上升、a 下降，第一個交會點
    return dict(grid=g, too_cheap=tc, cheap=ch, expensive=ex, too_expensive=te,
                pmc=cross(tc, ex), pme=cross(ch, te), opp=cross(tc, te), ipp=cross(ch, ex))


P_BUY = {1: 0.0, 2: 0.05, 3: 0.15, 4: 0.35, 5: 0.60}   # 把「會買嗎」1–5 分換成機率；假設值，不是研究結果


def nms_demand(df, prices, weights=P_BUY):
    """每個價格下的預期購買比例：太便宜與太貴的價格記 0，中間線性內插。"""
    y = np.zeros(len(prices)); p = np.asarray(prices, float)
    for r in df.itertuples():
        y += np.interp(p, [r.too_cheap, r.cheap, r.expensive, r.too_expensive],
                       [0, weights[r.buy_at_cheap], weights[r.buy_at_expensive], 0], left=0, right=0)
    return y / len(df)


COLS = ["價格（每百元）", "範本", "AI 草稿", "含出勤", "專人導入", "都不要"]


def cbc_design(df):
    """回傳 X[題, 4 個選項, 6 欄] 與選了第幾個（0–2 是方案，3 是都不要）。基準：手動、無出勤、線上支援。"""
    X = np.zeros((len(df), 4, len(COLS)))
    for i in (1, 2, 3):
        X[:, i - 1, 0] = df[f"price{i}"] / 100
        X[:, i - 1, 1] = df[f"sched{i}"] == "範本"; X[:, i - 1, 2] = df[f"sched{i}"] == "AI 草稿"
        X[:, i - 1, 3] = df[f"att{i}"] == "有"; X[:, i - 1, 4] = df[f"support{i}"] == "專人導入"
    X[:, 3, 5] = 1
    return X, np.where(df.choice == 0, 3, df.choice - 1)


def mnl_prob(X, beta):
    v = X @ beta; v = v - v.max(-1, keepdims=True); e = np.exp(v)
    return e / e.sum(-1, keepdims=True)


def mnl_fit(df):
    """最大概似。回傳 (beta, 標準誤)。同一人的 8 題當成獨立，標準誤因此偏小。"""
    X, y = cbc_design(df); n = np.arange(len(y))
    def f(b):
        p = mnl_prob(X, b)
        return -np.log(p[n, y]).sum(), -(X[n, y] - (p[..., None] * X).sum(1)).sum(0)
    r = minimize(f, np.zeros(X.shape[2]), jac=True, method="BFGS")
    p = mnl_prob(X, r.x); mean = (p[..., None] * X).sum(1)
    H = np.einsum("ij,ijk,ijl->kl", p, X, X) - mean.T @ mean
    return r.x, np.sqrt(np.diag(np.linalg.inv(H)))


def wtp(beta):
    """每個屬性值多少錢（元／店／月）＝效用 ÷ 價格係數。價格係數不為負時沒有意義。"""
    if beta[0] >= 0: raise ValueError("價格係數不是負的，換算不出願付價格")
    return {c: float(-b / beta[0] * 100) for c, b in zip(COLS[1:5], beta[1:5])}


def survey(): return load("price_survey")
def conjoint(): return load("conjoint")
