"""passk.py：本章用到的估計量與檢定，只用標準函式庫（不需要 scipy）。

每個函式的出處：
  pass_at_k   Chen et al. 2021（arXiv 2107.03374）式 (1) 與 Figure 3 的數值穩定寫法
  pass_hat_k  Yao et al. 2024（τ-bench，arXiv 2406.12045）§3 的 pass^k 無偏估計 C(c,k)/C(n,k)
  wald        常態近似區間 p̂ ± z·sqrt(p̂(1−p̂)/n)（教科書寫法，Miller 2024 式 (2)(3) 的 Bernoulli 特例）
  wilson      Wilson 1927 的 score 區間（Brown, Cai & DasGupta 2001 的比較裡推薦小 n 使用）
  clopper_pearson  Clopper & Pearson 1934 的「精確」區間：用二項分布的累積機率反解，這裡用二分法
  fisher_exact     Fisher 精確檢定；雙尾 = 所有「機率 ≤ 觀察到的表」的表的機率總和（R fisher.test、scipy 的預設定義），
                   用 Fraction 精確計算，不需要浮點容差
"""

from fractions import Fraction
from math import ceil, comb, log, sqrt
from statistics import NormalDist

Z95 = NormalDist().inv_cdf(0.975)  # 1.959963984540054


def pass_at_k(n: int, c: int, k: int) -> float:
    """n 次裡 c 次成功，估計「抽 k 次至少一次成功」的機率。無偏，要求 k <= n。"""
    if not 0 <= c <= n or not 1 <= k <= n:
        raise ValueError("需要 0 <= c <= n 且 1 <= k <= n")
    if n - c < k:  # 失敗的不夠湊成 k 個：任何 k 個裡一定有成功的
        return 1.0
    # 1 − C(n−c, k)/C(n, k) 展開成連乘：Π_{i=n−c+1..n} (1 − k/i)，避免算出天文數字
    prod = 1.0
    for i in range(n - c + 1, n + 1):
        prod *= 1.0 - k / i
    return 1.0 - prod


def pass_at_k_exact(n: int, c: int, k: int) -> Fraction:
    """同上，用整數組合數精確計算（拿來對照連乘寫法）。"""
    return 1 - Fraction(comb(n - c, k), comb(n, k))


def pass_hat_k(n: int, c: int, k: int) -> float:
    """τ-bench 的 pass^k：抽 k 次全部成功的機率，無偏估計 C(c, k)/C(n, k)。"""
    if not 0 <= c <= n or not 1 <= k <= n:
        raise ValueError("需要 0 <= c <= n 且 1 <= k <= n")
    return comb(c, k) / comb(n, k)


def naive_pass_at_k(n: int, c: int, k: int) -> float:
    """天真估計：先算 p̂ = c/n，再代進 1 − (1 − p̂)^k。Chen 等的附錄 A 證明它系統性低估。"""
    return 1.0 - (1.0 - c / n) ** k


def naive_pass_hat_k(n: int, c: int, k: int) -> float:
    """天真估計：p̂^k。p^k 是凸函數，所以它系統性高估（Jensen 不等式）。"""
    return (c / n) ** k


def wald(c: int, n: int, z: float = Z95) -> tuple[float, float]:
    p = c / n
    h = z * sqrt(p * (1 - p) / n)
    return max(0.0, p - h), min(1.0, p + h)


def wilson(c: int, n: int, z: float = Z95) -> tuple[float, float]:
    p = c / n
    denom = 1 + z * z / n
    center = (p + z * z / (2 * n)) / denom
    half = z * sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / denom
    return max(0.0, center - half), min(1.0, center + half)


def binom_cdf(c: int, n: int, p: float) -> float:
    return sum(comb(n, i) * p**i * (1 - p) ** (n - i) for i in range(c + 1))


def clopper_pearson(c: int, n: int, alpha: float = 0.05) -> tuple[float, float]:
    def solve(g, target: float) -> float:  # g 對 p 單調遞增；二分 60 次（精度約 1e-18）
        lo, hi = 0.0, 1.0
        for _ in range(60):
            mid = (lo + hi) / 2
            lo, hi = (mid, hi) if g(mid) < target else (lo, mid)
        return (lo + hi) / 2

    # 下界 L：P(X >= c | L) = α/2；上界 U：P(X <= c | U) = α/2
    lower = 0.0 if c == 0 else solve(lambda p: 1 - binom_cdf(c - 1, n, p), alpha / 2)
    upper = 1.0 if c == n else solve(lambda p: -binom_cdf(c, n, p), -alpha / 2)
    return lower, upper


def coverage(interval, n: int, p: float) -> float:
    """真實比例是 p、跑 n 次時，區間蓋到 p 的機率（對 c = 0..n 精確加總，沒有亂數）。"""
    total = 0.0
    for c in range(n + 1):
        lo, hi = interval(c, n)
        if lo <= p <= hi:
            total += comb(n, c) * p**c * (1 - p) ** (n - c)
    return total


def fisher_exact(a: int, b: int, c: int, d: int) -> Fraction:
    """2×2 表 [[a, b], [c, d]]（列 = 設定，欄 = 成功/失敗）的雙尾 Fisher 精確檢定 p 值。"""
    r1, c1, n = a + b, a + c, a + b + c + d

    def prob(x: int) -> Fraction:  # 邊際固定時，左上角 = x 的超幾何機率
        return Fraction(comb(c1, x) * comb(n - c1, r1 - x), comb(n, r1))

    lo, hi = max(0, r1 - (n - c1)), min(r1, c1)
    p_obs = prob(a)
    return sum((q for x in range(lo, hi + 1) if (q := prob(x)) <= p_obs), Fraction(0))


def runs_for_detection(p: float, target: float = 0.95) -> int:
    """單次抓到的機率是 p，要跑幾次才有 target 的機率至少抓到一次：1 − (1 − p)^k >= target。"""
    return 1 if p >= 1 else ceil(log(1 - target) / log(1 - p))


def zero_failure_runs(max_fail_rate: float, confidence: float = 0.95) -> int:
    """連續 n 次全過，才能以 confidence 的信心說失敗率 < max_fail_rate：(1 − r)^n <= 1 − confidence。"""
    n = 1
    while (1 - max_fail_rate) ** n > 1 - confidence:
        n += 1
    return n
