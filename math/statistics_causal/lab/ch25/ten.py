"""十個人，手算 Kaplan–Meier 與 Greenwood。"""
from fractions import Fraction

from common import est, np, sim, txt

PEOPLE = [(1, 1), (2, 1), (2, 0), (3, 1), (4, 0), (5, 1), (5, 1), (7, 0), (9, 1), (12, 0)]  # (看到幾個月, 退了沒)
print("  " + "  ".join(f"{t}{'' if e else '+'}" for t, e in PEOPLE) + "　（+ 表示還在訂）")
s, g, rows = Fraction(1), 0.0, []
for m in sorted({t for t, e in PEOPLE if e}):
    n = sum(t >= m for t, _ in PEOPLE)                     # 撐到這個月的人
    d = sum(t == m and e for t, e in PEOPLE)               # 這個月退的
    s *= 1 - Fraction(d, n)
    g += d / (n * (n - d))
    se = float(s) * g ** 0.5
    w = 1.96 * g ** 0.5 / abs(np.log(float(s)))
    lo, hi = float(s) ** np.exp(w), float(s) ** np.exp(-w)
    rows.append([f"{m}", f"{n}", f"{d}", f"{n - d}/{n}", f"{float(s):.3f}", f"{se:.3f}", f"{float(s) - 1.96 * se:.2f}～{float(s) + 1.96 * se:.2f}", f"{lo:.2f}～{hi:.2f}"])
print(txt.table(rows, ["第幾月", "還在場", "退了", "撐過", "存活率", "標準誤", "±1.96 倍", "對數版"]))
t, e = np.array(PEOPLE).T
_, s2, se2 = est.km(t, e)
print(f"  和 est.km 核對：{'一致' if np.allclose([float(r[4]) for r in rows], s2, atol=5e-4) and np.allclose([float(r[5]) for r in rows], se2, atol=5e-4) else '不符'}")


def cover(n, reps=4000, month=6.0):
    """每月固定 8% 的風險、設限均勻落在 0～18 個月；第 6 個月的存活率。"""
    truth, hit = np.exp(-0.08 * month), np.zeros(2)
    G = np.random.default_rng(6)
    for _ in range(reps):
        life, end = G.exponential(1 / 0.08, n), G.uniform(0, 18, n)
        a, b, c = est.km(np.minimum(life, end), life <= end)
        i = np.searchsorted(a, month, "right") - 1
        S, se = (b[i], c[i]) if i >= 0 else (1.0, 0.0)
        hit[0] += abs(S - truth) <= 1.96 * se
        if 0 < S < 1:
            w = 1.96 * se / S / abs(np.log(S))
            hit[1] += S ** np.exp(w) <= truth <= S ** np.exp(-w)
    return hit / reps


print("[95% 區間的命中] 第 6 個月的存活率，各 4,000 次")
print(txt.table([[f"{n} 人", *(f"{100 * v:.0f}%" for v in cover(n))] for n in (15, 30, 100, 400)], ["", "±1.96 倍", "對數版"]))
