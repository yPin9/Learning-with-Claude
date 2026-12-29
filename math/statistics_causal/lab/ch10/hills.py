"""檢定力：沒有效果的山、有效果的山、中間那條線。公式對模擬。加 --wrong 會忘記有兩組。"""
import sys

import numpy as np
from scipy import stats

from common import Z, est, experiments, orders_pmf, sim, txt

WRONG = "--wrong" in sys.argv
k, p0, p1 = orders_pmf()
mean = lambda p: float(k @ p)  # noqa: E731
sd = np.sqrt(np.mean([k ** 2 @ p - mean(p) ** 2 for p in (p0, p1)]))
true = mean(p1) - mean(p0)


def draw(n, rows=7, cols=61, lo=-0.15, hi=0.20):
    se = sd * np.sqrt(2 / n)
    x = np.linspace(lo, hi, cols)
    h0, h1 = (stats.norm.pdf(x, m, se) / stats.norm.pdf(0, 0, se) * (rows - 0.5) for m in (0, true))
    line = int(np.argmin(np.abs(x - Z * se)))
    out = []
    for r in range(rows - 1, -1, -1):
        row = ["█" if c > line and h1[c] >= r + 0.25 else "░" if h1[c] >= r + 0.25 else " " for c in range(cols)]
        for c in range(cols):
            if r <= h0[c] < r + 1 and row[c] != "█":
                row[c] = "·"
        row[line] = "┃"
        out.append("  " + "".join(row).rstrip())
    axis = [" "] * cols
    for v in (-0.1, 0.0, 0.1, 0.2):
        t = f"{v:+.1f}" if v else "0"
        c = min(int(np.argmin(np.abs(x - v))), cols - len(t))
        axis[c:c + len(t)] = t
    return "\n".join(out + ["  " + "─" * cols, "  " + "".join(axis)])


print(f"[每人單數] 真正的效果 {true:+.3f}，標準差 {sd:.2f}")
for n in (2_000, 20_000):
    print(f"每組 {n:,} 人：線在 {Z * sd * np.sqrt(2 / n):+.3f}")
    print(draw(n))
print("  ·沒有效果的山　░有效果，沒過線（漏報）　█有效果，過線（檢定力）　┃顯著的線")
g, rows, bad = sim.rng(1), [], 0
for n in (1_000, 2_000, 5_000, 10_000, 20_000, 40_000):
    d, se = experiments(k, p0, p1, n, 20_000, g)
    hit, mc = sim.rate(np.abs(d / se) > Z)
    f = est.power(true, n, sd / np.sqrt(2) if WRONG else sd)
    ok = abs(f - hit) < 0.015
    bad += not ok
    rows.append([f"{n:,}", f"{sd * np.sqrt(2 / n):.4f}", f"{true / (sd * np.sqrt(2 / n)):.2f}", f"{100 * f:.0f}%", f"{100 * hit:.1f}%", "ok" if ok else "不符"])
print("[檢定力] 公式對模擬（每列 20,000 次實驗，模擬誤差最多 ±0.4）")
print(txt.table(rows, ["每組幾人", "標準誤", "效果是幾個標準誤", "公式", "模擬", ""]))
sys.exit(int(bad > 0))
