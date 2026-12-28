"""訂房表單 11 欄（control）對 5 欄（variant）的 A/B 測試。用法：uv run python ch19/analyze.py [srm|main|guard|segment ...]"""
import csv
import sys
import numpy as np
from scipy import stats

R = list(csv.DictReader(open("data/ab_booking_form.csv", encoding="utf-8")))
D = {g: np.array([[int(r["attempts"]), int(r["successes"]), int(r["cancelled_24h"])] for r in R if r["group"] == g]) for g in ("control", "variant")}
C, V = D["control"], D["variant"]


def ratio(num, den):
    """使用者層級的比值與它的變異數（delta method）。num、den 是每位使用者一個數。"""
    n, r = len(num), num.sum() / den.sum()
    return r, np.sum((num - r * den) ** 2) / (n - 1) * n / den.sum() ** 2


def diff(i, j):  # 第 i 欄 ÷ 第 j 欄，variant − control
    (a, va), (b, vb) = ratio(C[:, i], C[:, j]), ratio(V[:, i], V[:, j])
    d, se = b - a, (va + vb) ** 0.5
    return a, b, d, se, 2 * stats.norm.sf(abs(d / se))


def naive(i, j):  # 錯誤示範：把每一次嘗試當成獨立樣本
    a, b = C[:, i].sum() / C[:, j].sum(), V[:, i].sum() / V[:, j].sum()
    return (a * (1 - a) / C[:, j].sum() + b * (1 - b) / V[:, j].sum()) ** 0.5


def boot(i, j, reps=4000, rng=np.random.default_rng(19)):  # 重抽使用者，不是重抽嘗試
    def one(X):
        s = X[rng.integers(0, len(X), (reps, len(X)))].sum(axis=1)
        return s[:, i] / s[:, j]
    return np.percentile(one(V) - one(C), [2.5, 97.5])


def srm():
    c, v = len(C), len(V)
    p = stats.chisquare([c, v]).pvalue
    print(f"[SRM] control {c} 人、variant {v} 人，期望 1:1，卡方 p={p:.3f}")
    bad = v - 250
    print(f"  假如 variant 少記到 250 人（{c}:{bad}），p={stats.chisquare([c, bad]).pvalue:.1e}")


def show(title, i, j):
    a, b, d, se, p = diff(i, j)
    lo, hi = d - 1.96 * se, d + 1.96 * se
    bl, bh = boot(i, j)
    n = naive(i, j)
    print(f"[{title}] control {a:.1%} → variant {b:.1%}，差 {100 * d:+.1f} 個百分點，p={p:.1e}")
    print(f"  95% 區間 delta method {100 * lo:+.2f}～{100 * hi:+.2f}；bootstrap {100 * bl:+.2f}～{100 * bh:+.2f}")
    print(f"  標準誤 以使用者為單位 {100 * se:.2f}；把每次嘗試當獨立 {100 * n:.2f}")


def main():
    print(f"  平均每人嘗試 control {C[:, 0].mean():.2f}、variant {V[:, 0].mean():.2f} 次")
    show("主指標：訂房完成率", 1, 0)


def guard():
    show("護欄：24 小時內取消率", 2, 1)
    keep = [(X[:, 1] - X[:, 2]).sum() / X[:, 0].sum() for X in (C, V)]
    a, va = ratio(C[:, 1] - C[:, 2], C[:, 0]); b, vb = ratio(V[:, 1] - V[:, 2], V[:, 0])
    d, se = b - a, (va + vb) ** 0.5
    print(f"[訂到而且 24 小時後還留著 ÷ 嘗試] {keep[0]:.1%} → {keep[1]:.1%}，差 {100 * d:+.1f} 個百分點（{100 * (d - 1.96 * se):+.1f}～{100 * (d + 1.96 * se):+.1f}）")
    per = lambda X: 1000 / X[:, 0].sum()
    for name, X in (("control", C), ("variant", V)):
        s, c = X[:, 1].sum() * per(X), X[:, 2].sum() * per(X)
        print(f"  每 1000 次嘗試，{name}：訂到 {s:.0f}，其中 {c:.0f} 筆在 24 小時內取消，留下 {s - c:.0f}")


for f in sys.argv[1:] or ["srm", "main", "guard"]:
    {"srm": srm, "main": main, "guard": guard}[f]()
