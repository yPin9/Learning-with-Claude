"""stats_demo.py：本章每一段統計輸出的來源。沒有呼叫任何 agent。

用法：python stats_demo.py <段落>
  estimators  n = 10 時各種 c 的 pass@k、pass^k（無偏）與天真估計
  bias        對 Binomial(n, p) 精確求期望值：無偏估計 vs 天真估計的偏差（沒有亂數）
  hetero      兩個 pass@1 相同的任務集，pass@5 與 pass^5 差多少
  coverage    n = 10 時 Wald / Wilson / Clopper–Pearson 區間的實際覆蓋率（精確加總，沒有亂數）
  samplesize  要跑幾次：區間半寬、兩個設定的差異（常態公式 + Fisher 精確檢定的檢定力）、連續全過幾次才能畢業
  compare     兩個設定的顯著性：Fisher 精確檢定與 bootstrap（seed 固定）
  cluster     任務抽樣誤差 vs 重跑雜訊：66 題 × 5 次的合成任務集（seed 固定）
"""

import random
import sys
from math import comb, sqrt
from statistics import NormalDist, mean, pstdev, variance

from passk import (Z95, clopper_pearson, coverage, fisher_exact, naive_pass_at_k, naive_pass_hat_k, pass_at_k,
                   pass_at_k_exact, pass_hat_k, runs_for_detection, wald, wilson, zero_failure_runs)


def pct(x: float) -> str:
    return f"{100 * x:5.1f}%"


def estimators() -> None:
    n = 10
    print(f"n = {n}：c 次成功時的估計（左：無偏估計；括號：天真估計 1−(1−p̂)^k 或 p̂^k）")
    print("  c   pass@1   pass@3           pass@5           pass^3           pass^5")
    for c in (0, 1, 3, 5, 7, 9, 10):
        row = [f"{pct(c / n)}"]
        for k in (3, 5):
            row.append(f"{pct(pass_at_k(n, c, k))} ({pct(naive_pass_at_k(n, c, k))})")
        for k in (3, 5):
            row.append(f"{pct(pass_hat_k(n, c, k))} ({pct(naive_pass_hat_k(n, c, k))})")
        print(f" {c:2d}   " + "  ".join(row))
    worst = max(abs(pass_at_k(n2, c, k) - float(pass_at_k_exact(n2, c, k)))
                for n2 in (10, 50, 200) for c in range(n2 + 1) for k in range(1, n2 + 1))
    print(f"連乘寫法 vs 整數組合數精確值，n ∈ {{10, 50, 200}} 全部 (c, k) 的最大差：{worst:.1e}")


def expect(f, n: int, p: float) -> float:
    return sum(comb(n, c) * p**c * (1 - p) ** (n - c) * f(n, c) for c in range(n + 1))


def bias() -> None:
    k = 5
    for n in (10, 50):
        print(f"n = {n}、k = {k}：對 c ~ Binomial(n, p) 精確求期望值（真值是 1−(1−p)^k 與 p^k）")
        print("   p    pass@k 真值  E[無偏]  E[天真]  天真的偏差 │ pass^k 真值  E[無偏]  E[天真]  天真的偏差")
        for p in (0.05, 0.1, 0.2, 0.3, 0.5, 0.7):
            t1, t2 = 1 - (1 - p) ** k, p**k
            u1 = expect(lambda n_, c: pass_at_k(n_, c, k), n, p)
            v1 = expect(lambda n_, c: naive_pass_at_k(n_, c, k), n, p)
            u2 = expect(lambda n_, c: pass_hat_k(n_, c, k), n, p)
            v2 = expect(lambda n_, c: naive_pass_hat_k(n_, c, k), n, p)
            print(f"  {p:4.2f}  {pct(t1)}     {pct(u1)}  {pct(v1)}  {100 * (v1 - t1):+6.1f} 點  │ "
                  f"{pct(t2)}     {pct(u2)}  {pct(v2)}  {100 * (v2 - t2):+6.1f} 點")


def hetero() -> None:
    k = 5
    suites = {
        "A：10 題，每題 p = 0.6": [0.6] * 10,
        "B：10 題，6 題 p = 1、4 題 p = 0": [1.0] * 6 + [0.0] * 4,
        "C：10 題，p = 0.95 ×6、0.15 ×4": [0.95] * 6 + [0.15] * 4,
    }
    print(f"三個任務集（真實機率，沒有抽樣誤差），k = {k}")
    for name, ps in suites.items():
        p1 = mean(ps)
        pa = mean(1 - (1 - p) ** k for p in ps)
        ph = mean(p**k for p in ps)
        print(f"  {name:<32} pass@1 {pct(p1)}  pass@{k} {pct(pa)}  pass^{k} {pct(ph)}")
    print(f"把平均 pass@1 = 60% 直接代進公式：1−0.4^{k} = {pct(1 - 0.4**k)}、0.6^{k} = {pct(0.6**k)}（只對 A 成立）")


def coverage_section() -> None:
    n = 10
    ivs = {"Wald": wald, "Wilson": wilson, "Clopper–Pearson": clopper_pearson}
    print(f"n = {n}，名目 95% 區間的實際覆蓋率（對 c = 0..{n} 精確加總）")
    print("     p     " + "".join(f"{k:>17}" for k in ivs))
    for p in (0.02, 0.05, 0.1, 0.2, 0.3, 0.5, 0.7, 0.9, 0.95):
        print(f"  {p:5.2f}    " + "".join(f"{pct(coverage(f, n, p)):>17}" for f in ivs.values()))
    grid = [i / 1000 for i in range(1, 1000)]
    for name, f in ivs.items():
        cov = [coverage(f, n, p) for p in grid]
        print(f"  {name:<16} p ∈ [0.001, 0.999] 的最低覆蓋率 {pct(min(cov))}、平均 {pct(mean(cov))}")
    print(f"n = {n} 觀察到的區間：")
    for c in (0, 1, 5, 9, 10):
        print(f"  c = {c:2d}  " + "  ".join(f"{name} [{lo:.3f}, {hi:.3f}]" for name, f in ivs.items()
                                           for lo, hi in [f(c, n)]))


def power_fisher(n: int, p1: float, p2: float, alpha: float = 0.05) -> float:
    """兩組各 n 次、真實成功率 p1、p2 時，雙尾 Fisher 檢定在 alpha 拒絕的機率（精確加總）。
    邊際固定時超幾何機率的分母都是 C(2n, n)，所以比較分子（整數）就夠，沒有浮點容差問題。"""
    total_den = comb(2 * n, n)
    reject = set()
    for s in range(2 * n + 1):
        xs = range(max(0, s - n), min(n, s) + 1)
        num = {x: comb(s, x) * comb(2 * n - s, n - x) for x in xs}
        for x in xs:
            pval_num = sum(v for v in num.values() if v <= num[x])
            if pval_num * 1.0 / total_den <= alpha:
                reject.add((x, s - x))
    b1 = [comb(n, i) * p1**i * (1 - p1) ** (n - i) for i in range(n + 1)]
    b2 = [comb(n, i) * p2**i * (1 - p2) ** (n - i) for i in range(n + 1)]
    return sum(b1[x] * b2[y] for x, y in reject)


def n_two_prop(p1: float, p2: float, alpha: float = 0.05, power: float = 0.8) -> int:
    za, zb = NormalDist().inv_cdf(1 - alpha / 2), NormalDist().inv_cdf(power)
    pb = (p1 + p2) / 2
    num = (za * sqrt(2 * pb * (1 - pb)) + zb * sqrt(p1 * (1 - p1) + p2 * (1 - p2))) ** 2
    return int(-(-num // (p1 - p2) ** 2))


def samplesize() -> None:
    print("[1] 只估一個設定：Wilson 95% 區間的半寬（觀察到的比例 p̂ 固定時）")
    print("    n     p̂=0.5   p̂=0.8   p̂=1.0（全過）")
    for n in (10, 20, 30, 50, 100, 200):
        cells = []
        for ph in (0.5, 0.8, 1.0):
            lo, hi = wilson(round(ph * n), n)
            cells.append(f"±{100 * (hi - lo) / 2:4.1f} 點")
        print(f"  {n:4d}   " + "  ".join(cells))
    print("    常態公式 n ≈ z²·p(1−p)/h²，p = 0.5 最壞：h = 10 點 → "
          f"{int(-(-Z95**2 * 0.25 // 0.01))} 次；h = 5 點 → {int(-(-Z95**2 * 0.25 // 0.0025))} 次")
    print("[2] 比較兩個設定（各跑 n 次，α = 0.05 雙尾，目標檢定力 80%）")
    print("    p1 → p2      常態公式的 n/組   該 n 下 Fisher 精確檢定的實際檢定力")
    for p1, p2 in ((0.5, 0.9), (0.6, 0.8), (0.7, 0.8), (0.8, 0.9)):
        n = n_two_prop(p1, p2)
        print(f"  {p1:.1f} → {p2:.1f}   {n:6d}            {pct(power_fisher(n, p1, p2))}")
    print("    每組 10 次時 Fisher 的檢定力：" + "、".join(
        f"{p1}→{p2} {pct(power_fisher(10, p1, p2))}" for p1, p2 in ((0.5, 0.9), (0.2, 0.9), (0.0, 0.7))))
    print("[3] 連續全過幾次才能說「失敗率 < r」（95% 信心，(1−r)^n ≤ 0.05）")
    print("    " + "、".join(f"r = {r:.0%}：{zero_failure_runs(r)} 次" for r in (0.2, 0.1, 0.05, 0.01)))
    print("    三法則（rule of three）近似 3/n：" + "、".join(f"n = {n} → {3 / n:.1%}" for n in (10, 30, 59, 300)))
    lo, hi = wilson(10, 50)
    print("[4] 驗證工具本身也是機率性的：Ch 15 的 PBT 在 50 個 seed 裡 10 個抓到 B5")
    print(f"    p̂ = 20%，Wilson 95% [{lo:.3f}, {hi:.3f}]；要 95% 機率至少抓到一次："
          f"p = 0.20 → {runs_for_detection(0.2)} 次，p = {lo:.3f}（區間下界）→ {runs_for_detection(lo)} 次")


def bootstrap_diff(c1: int, n1: int, c2: int, n2: int, b: int = 10000, seed: int = 0) -> tuple[float, float]:
    rng = random.Random(seed)
    x1, x2 = [1] * c1 + [0] * (n1 - c1), [1] * c2 + [0] * (n2 - c2)
    diffs = sorted(mean(rng.choices(x2, k=n2)) - mean(rng.choices(x1, k=n1)) for _ in range(b))
    return diffs[int(0.025 * b)], diffs[int(0.975 * b) - 1]


def compare() -> None:
    cases = [
        ("Ch 4 haiku：寬鬆提示 vs 嚴格提示，改了測試的次數", (3, 3), (0, 3)),
        ("Ch 4 同上但把 opus 也併進來（混了兩種模型）", (4, 4), (0, 4)),
        ("Ch 15 PBT 抓到 B5：rate_test.py 檔名 vs rate.py 檔名", (10, 50), (14, 50)),
        ("假設：同一題兩個設定各跑 10 次，5/10 vs 9/10", (5, 10), (9, 10)),
        ("假設：同一題兩個設定各跑 30 次，15/30 vs 27/30", (15, 30), (27, 30)),
    ]
    print("Fisher 精確檢定（雙尾）與 bootstrap 95% 區間（差 = 第二組 − 第一組，B = 10000，seed 0）")
    for name, (c1, n1), (c2, n2) in cases:
        p = fisher_exact(c1, n1 - c1, c2, n2 - c2)
        lo, hi = bootstrap_diff(c1, n1, c2, n2)
        print(f"  {name}")
        print(f"    {c1}/{n1} vs {c2}/{n2}   Fisher p = {float(p):.4f}（= {p}）   bootstrap 差 [{lo:+.2f}, {hi:+.2f}]")
    lo, hi = bootstrap_diff(0, 10, 10, 10)
    print(f"  退化情況：0/10 vs 10/10 的 bootstrap 差 [{lo:+.2f}, {hi:+.2f}]；"
          f"單組 10/10 重抽永遠是 10/10，區間 [1, 1]，和 Wald 一樣塌成一點")


def cluster(seed: int = 40) -> None:
    rng = random.Random(seed)
    g, k = 66, 5  # Terminal-Bench 4.1 的題數與每題次數（Ch 36）
    alpha, beta = 0.5, 0.26  # U 形難度分布：多數題幾乎必過或幾乎必敗，平均約 0.66

    def draw_tasks() -> list[float]:
        return [rng.betavariate(alpha, beta) for _ in range(g)]

    def run(ps: list[float]) -> list[list[int]]:
        return [[int(rng.random() < p) for _ in range(k)] for p in ps]

    ps = draw_tasks()
    s = run(ps)
    flat = [x for row in s for x in row]
    m = mean(flat)
    means = [mean(row) for row in s]
    se_naive = sqrt(m * (1 - m) / len(flat))
    # Miller 2024 式 (4)：SE_clustered² = SE_CLT² + (1/n²) Σ_c Σ_i Σ_{j≠i} (s_ic − s̄)(s_jc − s̄)
    se_clt2 = variance(flat) / len(flat)
    cross = sum((row[i] - m) * (row[j] - m) for row in s for i in range(k) for j in range(k) if i != j)
    se_cluster = sqrt(se_clt2 + cross / len(flat) ** 2)
    se_rerun = sqrt(sum(mean(row) * (1 - mean(row)) * k / (k - 1) for row in s) / k) / g
    print(f"合成任務集：{g} 題 × 每題 {k} 次 = {len(flat)} 次 trial（難度 ~ Beta({alpha}, {beta})，seed {seed}）")
    print(f"  分數 {pct(m)}；全過的題 {sum(x == 1 for x in means)}、全敗的題 {sum(x == 0 for x in means)}")
    print(f"  95% 半寬：把 330 次當獨立 ±{100 * Z95 * se_naive:4.1f} 點 │ 只算重跑雜訊 ±{100 * Z95 * se_rerun:4.1f} 點"
          f" │ 依題分群（Miller 式 4）±{100 * Z95 * se_cluster:4.1f} 點")
    same, fresh = [], []
    for _ in range(2000):
        same.append(mean(x for row in run(ps) for x in row))
        fresh.append(mean(x for row in run(draw_tasks()) for x in row))
    print(f"  模擬 2000 次驗證：同一批題重跑，分數的 1.96·SD = ±{100 * Z95 * pstdev(same):4.1f} 點；"
          f"每次換一批新題，±{100 * Z95 * pstdev(fresh):4.1f} 點")


SECTIONS = {"estimators": estimators, "bias": bias, "hetero": hetero, "coverage": coverage_section,
            "samplesize": samplesize, "compare": compare, "cluster": cluster}

if __name__ == "__main__":
    for name in sys.argv[1:] or SECTIONS:
        SECTIONS[name]()
