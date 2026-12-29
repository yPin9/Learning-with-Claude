"""投資組合：預算內選哪幾個，並看答案對假設有多敏感。"""
from itertools import product
import numpy as np
from .data import load


def bets():
    b = load("bets"); return b.set_index("bet_id")


def value(b, p, gm, cost, years=3):
    """期望值（萬元）＝成功率 × 年毛利 × 年數 − 投入。刻意簡單：不折現、只有成功與失敗兩種結果。"""
    return p * gm * years - cost


def subsets(b):
    """所有規則允許的組合（布林矩陣，列＝組合，欄＝選項）。徵才不能同時繼續投入又下架；有相依的要一起選。"""
    ids = list(b.index); n = len(ids)
    S = np.array(list(product([False, True], repeat=n)))
    if "B8" in ids and "B9" in ids: S = S[~(S[:, ids.index("B8")] & S[:, ids.index("B9")])]
    for i, need in b.needs.items():
        if need: S = S[~S[:, ids.index(i)] | (S[:, ids.index(need)] if need in ids else False)]
    return S


def mid(b, k):
    return (b[f"{k}_low"] + b[f"{k}_high"]) / 2


def best(b, budget, val=None, cost=None, top=1):
    """預算內期望值最高的 top 個組合：[(價值, 成本, (選項, ...)), ...]。val、cost 預設用範圍中間值。"""
    cost = mid(b, "cost") if cost is None else cost
    val = value(b, mid(b, "p"), mid(b, "annual_gm"), cost) if val is None else val
    S = subsets(b); c = S @ np.asarray(cost, float); v = np.where(c <= budget, S @ np.asarray(val, float), -np.inf)
    return [(float(v[i]), float(c[i]), tuple(b.index[S[i]])) for i in np.argsort(-v)[:top]]


def pick_rate(b, budget, n=2000, seed=7):
    """每個選項在自己的範圍內抽 n 次、各解一次，回傳入選比例。抽樣彼此獨立是假設。"""
    r = np.random.default_rng(seed); S = subsets(b); hit = np.zeros(len(b))
    for _ in range(n):
        p, g, c = (r.uniform(b[f"{k}_low"], b[f"{k}_high"]) for k in ("p", "annual_gm", "cost"))
        v = np.where(S @ c <= budget, S @ value(b, p, g, c), -np.inf); hit += S[int(np.argmax(v))]
    return dict(zip(b.index, hit / n))
