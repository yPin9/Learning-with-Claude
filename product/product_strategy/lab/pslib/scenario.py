"""情境、敏感度、打平與蒙地卡羅。model 是吃一個 dict 回傳一個數字的函式。"""
import numpy as np


def _need(ranges):
    if not ranges: raise ValueError("沒有給任何參數範圍")
    for k, (lo, hi) in ranges.items():
        if lo > hi: raise ValueError(f"{k} 的下限大於上限")


def monte_carlo(model, ranges, n=20_000, seed=7):
    """每個參數在範圍內均勻抽、彼此獨立。回傳 n 個結果。獨立這件事是假設，現實常常一起變壞。"""
    _need(ranges); r = np.random.default_rng(seed)
    draws = {k: r.uniform(lo, hi, n) for k, (lo, hi) in ranges.items()}
    return np.array([model({k: v[i] for k, v in draws.items()}) for i in range(n)])


def tornado(model, ranges):
    """一次只動一個，其餘放中間。回傳 [(參數, 低端結果, 高端結果, 擺動)]，由大到小。"""
    _need(ranges); mid = {k: (a + b) / 2 for k, (a, b) in ranges.items()}
    out = [(k, model({**mid, k: a}), model({**mid, k: b})) for k, (a, b) in ranges.items()]
    return sorted([(k, x, y, abs(y - x)) for k, x, y in out], key=lambda t: -t[3])


def breakeven(model, base, key, lo, hi, target=0.0, tol=1e-6):
    """其他參數固定，key 要到多少結果才等於 target。範圍內沒有交會就回 None。"""
    f = lambda x: model({**base, key: x}) - target
    a, b = f(lo), f(hi)
    if a == 0: return lo
    if b == 0: return hi
    if a * b > 0: return None
    while hi - lo > tol * max(1, abs(hi)):
        m = (lo + hi) / 2
        if a * f(m) <= 0: hi = m
        else: lo, a = m, f(m)
    return (lo + hi) / 2
