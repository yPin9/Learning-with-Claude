"""短網址的編號：會不會撞、撞了怎麼辦、猜不猜得到。"""
import math
import random
import sys

sys.path.insert(0, ".")
from sdlab.case import SEED
from sdlab.stats import human, table


def any_collision(n, space): return 1 - math.exp(-n * (n - 1) / (2 * space))   # 生日問題的近似式


def simulate(n, space, trials=2_000, seed=SEED):
    rng = random.Random(seed); return sum(len({rng.randrange(space) for _ in range(n)}) < n for _ in range(trials)) / trials


if __name__ == "__main__":
    s3 = 62 ** 3; print("[公式對不對] 3 碼，共 238,328 種，隨機發 n 個，至少撞一次的機率")
    rows = [(n, f"{any_collision(n, s3):.0%}", f"{simulate(n, s3):.0%}") for n in (100, 300, 575, 1_000)]
    table(rows, ["n", "公式", "模擬 2,000 次"], right=(0, 1, 2)); assert all(abs(any_collision(n, s3) - simulate(n, s3)) < .04 for n in (100, 300, 575, 1_000))
    print("[五年後] 每月新增 1,000 萬個，共 6 億個"); n = 600_000_000
    table([(f"{k} 碼", f"{62 ** k:.1e}", human(1.177 * math.sqrt(62 ** k)), f"{n / 62 ** k:.2%}" if n / 62 ** k > 1e-5 else "幾乎 0", human(62 ** k / n)) for k in (6, 7, 8, 10)],
          ["長度", "共有幾種", "發到幾個，過半機率撞過一次", "第 6 億個撞到的機率", "亂猜幾次中一個"], right=(1, 2, 3, 4))
