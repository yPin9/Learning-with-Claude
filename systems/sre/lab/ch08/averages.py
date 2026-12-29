"""百分位不能平均：跨時間、跨機器各一個反例；桶可以相加。延遲是合成的，每分鐘的量取自 2/12 開賣。"""
import math
import random

from ch02.text import pad
from srelab.metrics import Metric, quantile
from srelab.sim import pct
from srelab.traffic import load, minute

FINE = tuple(round(0.05 * 1.15 ** i, 4) for i in range(48))      # 一格比一格寬 15%，到約 36 秒


def draw(rng, n, median, spread=0.5):
    return [median * math.exp(rng.gauss(0, spread)) for _ in range(n)]


def hist(values, buckets=FINE):
    m = Metric("histogram", "x", "", buckets)
    for v in values:
        m.observe(v)
    return m.data[()][0]                                          # 累積的次數


def add(*rows):
    return [sum(c) for c in zip(*rows)]


def q(row, p, buckets=FINE):
    return quantile(p, list(zip(buckets + (float("inf"),), row)))


def over_time(rng):
    a = minute("2027-02-12 12:00")
    volume = load("checkout")[0][a:a + 60]
    mins = [draw(rng, n, 2.6 if i < 12 else 0.6) for i, n in enumerate(volume)]      # 前 12 分鐘人多，也慢
    every = [v for m in mins for v in m]
    p99s = [pct(m, 99) for m in mins]
    print(f"[跨時間] 2/12 開賣第一小時，{len(every):,} 筆送出；前 12 分鐘占 {sum(volume[:12]) / len(every):.0%} 的量，也比較慢")
    print(f"  60 個「每分鐘 p99」的平均　 {sum(p99s) / 60:4.1f} 秒")
    print(f"  全部放在一起算的 p99　　　 {pct(every, 99):4.1f} 秒")
    print(f"  60 份桶相加再估的 p99　　　{q(add(*map(hist, mins)), 0.99):5.1f} 秒")


def over_machines(rng):
    print("[跨機器] 兩台訂單服務，第二台不正常（秒）")
    print("  " + "".join(pad(h, w, i > 0) for i, (h, w) in enumerate((
        ("第二台分到", 14), ("各台 p99", 14), ("平均", 8), ("整體 p99", 12), ("桶相加", 10)))))
    for share in (0.005, 0.5):
        n = round(20000 * share)
        one, two = draw(rng, 20000 - n, 0.5), draw(rng, n, 4)
        ps = [pct(x, 99) for x in (one, two)]
        cells = (f"{share:.1%}", f"{ps[0]:.1f}／{ps[1]:.1f}", f"{sum(ps) / 2:.1f}", f"{pct(one + two, 99):.1f}",
                 f"{q(add(hist(one), hist(two)), 0.99):.1f}")
        print("  " + "".join(pad(c, w, i > 0) for i, (c, w) in enumerate(zip(cells, (14, 14, 8, 12, 10)))))
    same = add(hist(one), hist(two)) == hist(one + two)
    print(f"  兩台的桶相加，和全部一起裝進桶裡，每一格相同嗎：{'相同' if same else '不同'}")


if __name__ == "__main__":
    rng = random.Random(8)
    over_time(rng)
    over_machines(rng)
