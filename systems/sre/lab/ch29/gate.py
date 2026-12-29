"""小量放行的判定：停、放大、還要等。

看不出來的時候一定回「還要等」，不回「放大」。沒有資料也是看不出來。
"""
from functools import cache
from math import exp, lgamma, log, log1p

WORST = 0.06                    # 想抓的最小壞法：和 INC-24 一樣多。要抓更小的，就要等更久


def _ln(n, k):
    return lgamma(n + 1) - lgamma(k + 1) - lgamma(n - k + 1)


@cache
def by_luck(new_n, new_bad, old_n, old_bad):
    """兩版其實一樣好時，新版分到這麼多次以上失敗的機率（Fisher 精確檢定，單尾）。"""
    n, bad, total = new_n + old_n, new_bad + old_bad, 0.0
    for k in range(max(new_bad, new_n + bad - n), min(bad, new_n) + 1):
        term = exp(_ln(bad, k) + _ln(n - bad, new_n - k) - _ln(n, new_n))
        total += term
        if term < 1e-12 and k > new_n * bad / n:                   # 過了高峰，後面的加起來可以忽略
            break
    return min(1.0, total)


@cache
def looks_fine(n, bad, worst=WORST):
    """如果新版真的壞到 worst，還只看到這麼少失敗的機率。"""
    return sum(exp(_ln(n, k) + k * log(worst) + (n - k) * log1p(-worst)) for k in range(bad + 1))


def need(bad=0, worst=WORST):
    """已經看到 bad 次失敗時，要幾筆才能說「沒有壞到 worst」。"""
    n = bad + 1
    while looks_fine(n, bad, worst) >= 0.05:
        n += 1
    return n


def judge(new_n, new_bad, old_n, old_bad, worst=WORST):
    if not 0 <= new_bad <= new_n or not 0 <= old_bad <= old_n:
        raise ValueError("失敗次數要在 0 和總數之間")
    worse = new_bad * old_n > old_bad * new_n               # 新版的失敗比例比較高，才值得算
    if new_bad >= 3 and old_n and worse and by_luck(new_n, new_bad, old_n, old_bad) < 0.01:
        return "停"
    if new_n and old_n and looks_fine(new_n, new_bad, worst) < 0.05:
        return "放大"
    return "還要等"
