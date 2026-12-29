"""沒有顯著，是沒有問題，還是看不見？用渡口的人數算檢定力。"""
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "ch11")]
from adjusted import at_least


def power(total, group, base, ratio, alpha=.05, n=4000, seed=16):
    """其他人被下調的機率 base，這一群是 ratio 倍；重演 n 次，單尾精確檢定抓到幾成。"""
    if not 0 < base * ratio <= 1 or not 0 < group < total:
        raise ValueError("機率要在 0 到 1 之間，兩群都要有人")
    r, memo, hit = np.random.default_rng(seed), {}, 0
    a, b = r.binomial(group, base * ratio, n), r.binomial(total - group, base, n)
    for k, d in zip(a, a + b):
        if (k, d) not in memo:
            memo[k, d] = at_least(int(k), group, int(d), total) if d else 1.0
        hit += memo[k, d] <= alpha
    return hit / n


if __name__ == "__main__":
    print("[下次只調了少數人] 29 人，這一群 7 人；單尾精確機率")
    for d, k in ((1, 1), (2, 1), (2, 2), (3, 2), (3, 3), (5, 5)):
        p = at_least(k, 7, d, 29)
        print(f"  下調 {d} 人、其中 {k} 人是這一群：{p:7.2%}  {'會亮' if p <= .05 else '不會亮'}（門檻 5%）")
    print("[檢定力] 真的有偏誤時，抓得到的機會（其他人 10% 被下調，這一群占四分之一）")
    print("  人數（這一群）   2 倍    3 倍    5 倍   沒有偏誤時誤報")
    for total, group in ((29, 7), (108, 27), (400, 100), (1000, 250)):
        print(f"  {total:>5}（{group:>3}）    " + "   ".join(f"{power(total, group, .1, x):5.0%}" for x in (2, 3, 5, 1)))
