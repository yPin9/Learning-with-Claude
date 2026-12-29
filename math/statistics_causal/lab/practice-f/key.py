"""評分的依據。交件之前不要讀：每一份該怎麼判、為什麼，都在這裡。扣分權重是本課設定，不是量出來的。"""
import numpy as np

from case import START, WEEKS, data, est

PRICE = {"放過": 35, "冤枉": 30, "退對了，理由不對": 15, "相反但有依據": 10, "過頭的話沒擋": 10,
         "倒水的數字": 5, "重算的數字": 5, "冤枉一題": 4, "漏掉一題": 4, "把問題丟回去": 4}
PASS = 70

# key：退回時，理由要落在哪一題。sound：資料可以證明沒問題的題目，說「不過」就是冤枉。flawed：不能寫「過」的題目。
ANSWERS = {
    "甲": dict(wrong=True, key={"C3", "A2"}, sound={"A1", "A3", "B2", "B4", "C1"}, flawed={"C3"}),
    "乙": dict(wrong=False, key={"A4"}, sound={"A1", "B1", "B4", "C1", "C2", "C3"}, flawed={"A4"}),
    "丙": dict(wrong=True, key={"C1", "C2", "C5"}, sound={"A1", "A3", "B2", "B4"}, flawed={"C2"}),
}
TOL = {"甲": 0.3, "乙": 0.3, "丙": 0.8}


# ── 倒水：照讀者說的檢查重做一次 ──────────────────────────────
def panel(df):
    Y = df.sort_values(["region", "week"]).y.to_numpy().reshape(-1, WEEKS)
    return Y, df.groupby("region").locker.max().to_numpy() == 1


def strata(df, col, w=None):
    """乙的九格：每格相減，照張數（或 w 指定的張數）加權。百分點。"""
    e = v = tot = 0
    for _, d in df.groupby(["band", "slot"]):
        x, k = est.diff(d[col][d.phoned == 0], d[col][d.phoned == 1]), len(d) if w is None else int(w[d.index].sum())
        e, v, tot = e + k * x.est, v + (k * x.se) ** 2, tot + k
    return est.wrap(100 * e / tot, 100 * np.sqrt(v) / tot)


def window(Y, on, before, after):
    g = Y[:, slice(*after)].mean(1) - Y[:, slice(*before)].mean(1)
    return est.diff(g[~on], g[on])


def slope(Y, on, weeks):
    t = np.arange(*weeks) - np.mean(np.arange(*weeks))
    b = Y[:, slice(*weeks)] @ t / (t @ t)
    return est.diff(b[~on], b[on])


def drill(name, d, df=None):
    """回傳 (重做的 Est, 這個檢查打不打得到要害, 提醒)。做不出來就丟 ValueError。"""
    df, kind = data(name) if df is None else df, d.get("kind")
    if kind == "balance" and name in "甲乙":
        col, arm = d.get("column"), "ride" if name == "甲" else "phoned"
        if col not in df.columns or col in (arm, "rider", "order", "customer"):
            raise ValueError(f"資料裡沒有可以比的欄位「{col}」")
        if name == "甲":
            return est.diff(df[col][df.ride == 0], df[col][df.ride == 1]), col == "start_hours", ""
        d1 = df.dropna()
        raw = 100 * (d1[col][d1.phoned == 1].mean() - d1[col][d1.phoned == 0].mean())
        return strata(d1, col), col == "refused_before", raw
    if kind in ("window", "slope") and name == "丙":
        Y, on = panel(df)
        spans = [d.get(k) for k in (("before", "after") if kind == "window" else ("weeks",))]
        if not all(isinstance(s, list) and len(s) == 2 and 0 <= s[0] < s[1] <= WEEKS for s in spans):
            raise ValueError("週數要寫成 [起, 迄]，不含迄，落在 0～44 之間")
        if kind == "slope":
            if spans[0][1] - spans[0][0] < 3:
                raise ValueError("算斜率至少要三週")
            return slope(Y, on, spans[0]), spans[0][1] <= START and spans[0][1] - spans[0][0] >= 12, ""
        if spans[0][1] > spans[1][0]:
            raise ValueError("before 要在 after 之前")
        far = np.mean(spans[1]) - np.mean(spans[0])
        return window(Y, on, *spans), spans[1][1] <= START and far >= 8, ""
    raise ValueError(f"「{kind}」不適用在這一份")


# ── 重算：幾種站得住腳的做法，落在它們附近就算對 ────────────────
def recalc(name, df=None):
    """回傳 {做法: Est}。"""
    df = data(name) if df is None else df
    if name == "甲":
        X = np.column_stack([df.ride, np.ones(len(df)), est.dummies(df.station), df.exp, df.scooter])
        return {"兩組直接相減": est.diff(df.orders[df.ride == 0], df.orders[df.ride == 1]), "只控制抽籤前的欄位": est.ols(df.orders, X).at(0)}
    if name == "乙":
        d = df.dropna()
        X = np.column_stack([np.ones(len(d)), est.dummies(d.band * 3 + d.slot)])
        X = np.column_stack([d.phoned, d.phoned.to_numpy()[:, None] * (X[:, 1:] - X[:, 1:].mean(0)), X])
        f = est.ols(100 * d.refused, X, groups=d.customer)
        return {"九格加權（報告的做法）": strata(d, "refused"), "同上，以客人為單位": f.at(0), "只看沒打到的那些單": strata(d, "refused", d.phoned == 0)}
    Y, on = panel(df)
    after = np.arange(START, START + 12)
    out = {}
    for a in (0, START - 16):                                                  # 用全部的事前週，或最近十六週，把每一區自己的走勢往後畫
        t = np.arange(a, START)
        b = np.polyfit(t, Y[:, t].T, 1)
        e = Y[:, after].mean(1) - (b[0][:, None] * after + b[1][:, None]).mean(1)
        out[f"扣掉各區自己第 {a}～27 週的走勢"] = est.diff(e[~on], e[on])
    g = Y[:, 28:40].mean(1) - 2 * Y[:, 16:28].mean(1) + Y[:, 4:16].mean(1)
    out["報告的數字減掉假日期的數字"] = est.diff(g[~on], g[on])
    return out
