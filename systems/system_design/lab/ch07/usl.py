"""用自己的量測配適 USL，看它能告訴你什麼、什麼時候會騙你。量測是合成的：真實曲線已知，加上 3% 的誤差。
X(N) ＝ γN ÷（1 ＋ α(N−1) ＋ βN(N−1)）。改寫成 N÷X ＝ c0 ＋ c1(N−1) ＋ c2·N(N−1)，就是一般的最小平方法。"""
import math
import random
import sys

sys.path.insert(0, ".")
from sdlab import case
from sdlab.stats import table

TRUE = dict(gamma=60, alpha=.03, beta=.0006)               # 一條連線每秒 60 次；3% 要排隊；互相協調的成本很小
ALL, FEW = (1, 2, 4, 8, 12, 16, 24, 32, 48, 64), (1, 2, 4, 6, 8, 12)


def usl(n, gamma, alpha, beta): return gamma * n / (1 + alpha * (n - 1) + beta * n * (n - 1))


def solve(a, b):
    """小型線性方程組，高斯消去。"""
    n = len(b); m = [row[:] + [x] for row, x in zip(a, b)]
    for i in range(n):
        p = max(range(i, n), key=lambda r: abs(m[r][i])); m[i], m[p] = m[p], m[i]
        for r in range(n):
            if r != i: k = m[r][i] / m[i][i]; m[r] = [x - k * y for x, y in zip(m[r], m[i])]
    return [m[i][n] / m[i][i] for i in range(n)]


def fit(points, coherency=True):
    """points 是 [(N, 每秒次數)]。coherency=False 就是 Amdahl 的形狀。每個點照相對誤差加權。"""
    if len({n for n, _ in points}) < 6: raise ValueError("至少要六種不同的 N，否則配得出來也不能信")
    rows = [([1, n - 1] + ([n * (n - 1)] if coherency else []), n / x) for n, x in points]
    k = len(rows[0][0]); w = [1 / y ** 2 for _, y in rows]
    a = [[sum(wi * r[i] * r[j] for wi, (r, _) in zip(w, rows)) for j in range(k)] for i in range(k)]
    c = solve(a, [sum(wi * r[i] * y for wi, (r, y) in zip(w, rows)) for i in range(k)])
    return dict(gamma=1 / c[0], alpha=c[1] / c[0], beta=c[2] / c[0] if coherency else 0)


def best(p): return math.sqrt((1 - p["alpha"]) / p["beta"]) if p["beta"] > 0 else math.inf


def measure(ns, seed): rng = random.Random(seed); return [(n, usl(n, **TRUE) * rng.gauss(1, .03)) for n in ns]


def main():
    print("[Amdahl] 有一部分工作只能一個一個做，加到 N 個時最多快幾倍")
    table([(f"{a:.0%}", *(f"{usl(n, 1, a, 0):.1f}" for n in (2, 4, 16, 64)), f"{1 / a:.0f}") for a in (.01, .05, .2)], ["只能輪流的比例", "2", "4", "16", "64", "無限多"], right=range(6))
    full, few = measure(ALL, case.SEED), measure(FEW, case.SEED); u, amdahl, early = fit(full), fit(full, False), fit(few)
    print("[配適] 每秒次數；量測含 3% 誤差"); rows = []
    for n in (*ALL, 96): rows.append((n, f"{dict(full)[n]:,.0f}" if n in ALL else "－", *(f"{usl(n, **p):,.0f}" for p in (u, amdahl, early)), f"{usl(n, **TRUE):,.0f}"))
    table(rows, ["同時幾條", "量到", "USL 用全部", "Amdahl 用全部", "USL 只用 N≤12", "真實曲線"], right=range(6))
    print(f"  USL 用全部：α {u['alpha']:.3f}、β {u['beta']:.5f}，最高點在 {best(u):.0f} 條；真實是 {best(TRUE):.0f} 條")
    tops = [(best(fit(measure(ns, s))), usl(64, **fit(measure(ns, s)))) for ns in (ALL, FEW) for s in range(1, 21)]
    rows = []
    for name, t in (("量到 64 條", tops[:20]), ("只量到 12 條", tops[20:])):
        ns = sorted(x for x, _ in t); xs = sorted(x for _, x in t)
        rows.append((name, f"{ns[0]:.0f}～" + ("沒有最高點" if ns[-1] == math.inf else f"{ns[-1]:.0f}"), f"{xs[0]:,.0f}～{xs[-1]:,.0f}"))
    print("[外推] 同一個系統量 20 次，各自配適"); table(rows, ["", "預測最高點在幾條", f"預測 64 條時每秒幾次（真實 {usl(64, **TRUE):,.0f}）"], right=(1, 2))
    print(f"[加倍換到多少] 從 16 到 32 條，吞吐是 {usl(32, **u) / usl(16, **u):.2f} 倍；32 到 64 是 {usl(64, **u) / usl(32, **u):.2f} 倍")


if __name__ == "__main__": main()
