"""不需要叢集：從一週的用量挑請求與上限。用量是合成的，一分鐘一個點。"""
import math
import random

from ch02.text import pad
from srelab.sim import pct


def week(sale=True, seed=7):
    """每分鐘的 (CPU 顆數, 記憶體 MiB)。平日白天高、半夜低；週五 12:00 起一小時大型開賣；記憶體每三天重啟一次、中間慢慢長。"""
    rng, cpu, mem = random.Random(seed), [], []
    for m in range(7 * 1440):
        day, hour = divmod(m, 1440)[0], m % 1440 / 60
        base = 0.18 * (1 + 0.75 * math.sin((hour - 9) / 24 * 2 * math.pi)) * rng.lognormvariate(0, 0.25)
        if sale and day == 4 and 12 <= hour < 13:
            base = rng.uniform(0.85, 1.0)
        cpu.append(base)
        mem.append(70 + 60 * (m % 4320) / 4320 + (25 if base > 0.8 else 0) + rng.uniform(-3, 3))
    return cpu, mem


def show(name, xs, unit, digits):
    cols = (("平均", sum(xs) / len(xs)), ("p95", pct(xs, 95)), ("p99", pct(xs, 99)), ("p99.9", pct(xs, 99.9)), ("最高", max(xs)))
    print("  " + pad(name, 26) + "　".join(f"{k} {v:.{digits}f}" for k, v in cols) + f"　{unit}")


if __name__ == "__main__":
    print("[一週的用量] 週五中午有一小時的大型開賣（合成資料，每分鐘一點，共 10,080 點）")
    cpu, mem = week()
    calm, _ = week(sale=False)
    show("CPU", cpu, "顆", 2)
    show("CPU（沒有開賣的那週）", calm, "顆", 2)
    show("記憶體", mem, "MiB", 0)
    print(f"  開賣那一小時占一週的 {60 / 10080:.2%}，比 1% 還少，所以 p99 看不到它")
