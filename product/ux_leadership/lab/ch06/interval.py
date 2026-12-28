"""小樣本的完成率區間：Wald、調整 Wald（Agresti-Coull 型）、精確法（Clopper-Pearson）。"""
import csv
import math
import numpy as np
from scipy.stats import beta, binom, fisher_exact

Z = 1.959964


def wald(x, n):
    p = x / n
    h = Z * math.sqrt(p * (1 - p) / n)
    return max(0, p - h), min(1, p + h)


def adjusted(x, n):
    return wald(x + Z * Z / 2, n + Z * Z)


def exact(x, n):
    return (beta.ppf(0.025, x, n - x + 1) if x else 0.0), (beta.ppf(0.975, x + 1, n - x) if x < n else 1.0)


if __name__ == "__main__":
    f = lambda ci: f"{ci[0]:>4.0%}～{ci[1]:<4.0%}"
    rows = list(csv.DictReader(open("data/usability_sessions.csv", encoding="utf-8")))
    done = lambda v, t: sum(int(r["success"]) for r in rows if r["version"] == v and r["task"] == t)
    print("[現行版，8 位參與者，95% 區間]")
    print("  任務  完成  Wald       調整 Wald  精確法")
    for t in ("T1", "T2", "T3", "T4"):
        x = done("v1", t)
        print(f"  {t}    {x}/8   {f(wald(x, 8))}  {f(adjusted(x, 8))}  {f(exact(x, 8))}")
    print("[宣稱 95%，實際蓋到真值的機率；n=8，直接用二項分布算]")
    for p in (0.5, 0.8, 0.95):
        w = binom.pmf(range(9), 8, p)
        cover = lambda m: sum(w[x] for x in range(9) if m(x, 8)[0] <= p <= m(x, 8)[1])
        print(f"  真值 {p:.0%}：Wald {cover(wald):.0%}、調整 Wald {cover(adjusted):.0%}、精確法 {cover(exact):.0%}")
    print("[同樣是 37.5%，人數不同]")
    for n in (8, 40, 200, 1000):
        print(f"  {round(n * 0.375):>3}/{n:<4} {f(adjusted(round(n * 0.375), n))}")
    print(f"[六位受訪者有四位提到] 4/6 {f(adjusted(4, 6))}")
    a, b = done("v1", "T2"), done("v2", "T2")
    print(f"[T2 改版前後] {a}/8 {f(adjusted(a, 8))} 對 {b}/8 {f(adjusted(b, 8))}；Fisher 精確檢定 p={fisher_exact([[a, 8 - a], [b, 8 - b]])[1]:.2f}")
    print("[一次都沒看到] 測 n 人、0 人遇到，真實比例的 95% 單側上限")
    print("  " + "、".join(f"n={n}：{1 - 0.05 ** (1 / n):.0%}" for n in (5, 8, 15, 30)))
