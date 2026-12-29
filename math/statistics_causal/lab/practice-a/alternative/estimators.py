"""另一組選擇：營收輕輕封頂並申報偏誤、典型用中段平均、改版堅持看平均。"""
import numpy as np

DECISIONS = {
    "revenue": dict(target="平均", cap=1900, known_bias=-2),
    "typical": dict(target="中段平均", cap=None),
    "change": dict(target="平均", cap=None, n=8_000, swap="正"),
}


def batches(x, f, k=20):
    """沒有公式的標準誤：切成 k 份各算一次，看這 k 個數字散多開，再除以 √k。"""
    v = np.array([f(p) for p in np.array_split(x, k)])
    return v.std(ddof=1) / np.sqrt(k)


def middle(x):
    s, q = np.sort(x), len(x) // 4
    return s[q:len(x) - q].mean()


def revenue(x, users, cap):
    w = np.minimum(x, cap)
    m, se = w.mean(), w.std(ddof=1) / np.sqrt(len(w))
    return users * m, users * (m - 1.96 * se), users * (m + 1.96 * se)


def typical(x, cap):
    m, se = middle(x), batches(x, middle)
    return m, m - 2.09 * se, m + 2.09 * se  # 只有 20 份，用 2.09 而不是 1.96（理由在 Ch 7）


def change(a, b, cap):
    d, se = b.mean() - a.mean(), np.sqrt(a.var(ddof=1) / len(a) + b.var(ddof=1) / len(b))
    return d, d - 1.96 * se, d + 1.96 * se
