"""參考解：三個決定、三個估計目標。cap 是封頂線（NT$），沒有封頂就是 None。"""
import numpy as np

DECISIONS = {
    "revenue": dict(target="平均", cap=None, known_bias=0),        # known_bias：已知會偏幾 %（低估是負的）
    "typical": dict(target="中位數", cap=None),
    "change": dict(target="封頂平均", cap=1157, n=5_000, swap="負"),  # swap：遇到 ch04/swap.py 那種改版，平均會報正還是負
}


def revenue(x, users, cap):
    """從一份樣本推整座城市兩週的營收：總額 ＝ 平均 × 人數。"""
    m, se = x.mean(), x.std(ddof=1) / np.sqrt(len(x))
    return users * m, users * (m - 1.96 * se), users * (m + 1.96 * se)


def typical(x, cap):
    """排在正中間的那個人花多少。
    區間：低於真正中位數的人數是二項(n, 0.5)，標準差 √n ÷ 2，所以往左右各數 0.98√n 個人。"""
    s, n = np.sort(x), len(x)
    step = 0.98 * np.sqrt(n)
    return np.median(s), s[int(np.floor(n / 2 - step))], s[int(np.ceil(n / 2 + step))]


def change(a, b, cap):
    """新版 − 舊版，每人超過 cap 的部分不算。兩組用同一條線，而且線在看資料之前就定好。"""
    a, b = np.minimum(a, cap), np.minimum(b, cap)
    d, se = b.mean() - a.mean(), np.sqrt(a.var(ddof=1) / len(a) + b.var(ddof=1) / len(b))
    return d, d - 1.96 * se, d + 1.96 * se
