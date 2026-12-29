"""同一個決定，丟進 1,000 個世界各過一年。所有機率與金額都是假設（萬元）。"""
import math
import random
import sys

sys.path.insert(0, ".")
from sdlab.stats import mean, pct, table

WORLDS = 1_000
# 省下的錢、一年出事的機率、出事時損失的中位數。損失用對數常態，sigma 0.8：多半不大，偶爾很大
BETS = {"甲 不做第二個區域": (800, 0.26, 60), "乙 不做還原演練": (6, 0.05, 1_000)}


def live(save, p, loss, seed):
    """每個世界的淨結果：省下的錢減掉損失。"""
    rng = random.Random(seed); out = []
    for _ in range(WORLDS):
        hurt = rng.random() < p; size = loss * rng.lognormvariate(0, 0.8)       # 兩個都抽，亂數的順序才不會因結果而變
        out.append((hurt, save - (size if hurt else 0)))
    return out


def summary(seed=37):
    rows = []
    for name, bet in BETS.items():
        w = live(*bet, seed); net = sorted(n for _, n in w)
        rows.append((name, f"{sum(h for h, _ in w)}", f"{mean(net):+,.0f}", f"{bet[0] - bet[1] * bet[2] * math.exp(0.32):+,.0f}", f"{pct(net, 1):+,.0f}", f"{sum(n < 0 for n in net)}"))      # exp(0.32)＝對數常態平均與中位數的比，sigma²÷2
    return rows


if __name__ == "__main__":
    print("1,000 個世界各過一年（萬元，都是假設）")
    table(summary(), ["決定", "出事的世界", "平均淨結果", "算式的期望值", "最差的 1%", "事後看來虧了的世界"], right=(1, 2, 3, 4, 5))
    s = [summary(k) for k in range(5)]
    for i, name in enumerate(BETS): print(f"  換五個種子，{name}：出事 {min(int(r[i][1]) for r in s)}～{max(int(r[i][1]) for r in s)} 個，平均 {'、'.join(r[i][2] for r in s)}")
    p, q = BETS["甲 不做第二個區域"][1], BETS["乙 不做還原演練"][1]
    print(f"一年後只看有沒有出事：甲出事而乙沒有，機率 {p * (1 - q):.0%}；反過來 {q * (1 - p):.0%}")
