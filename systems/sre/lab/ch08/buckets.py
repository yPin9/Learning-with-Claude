"""同一批等待時間，裝進三組不同的桶，估出來的 p99 差多少。資料是合成的。"""
import random

from ch02.text import pad
from ch08.averages import draw, hist, q
from srelab.sim import pct

LIMIT = 3                                                          # Ch 4 的規格：3 秒內得到明確答覆
SETS = {"現在的桶": (0.05, 0.1, 0.25, 0.5, 1, 2.5),
        "Go 函式庫預設": (0.005, 0.01, 0.025, 0.05, 0.1, 0.25, 0.5, 1, 2.5, 5, 10),
        "照問題切": (0.25, 0.5, 0.8, 1.5, 3, 5, 10, 30)}


def within(row, buckets, limit):
    """limit 秒內的比例，回傳 (最少, 最多)。剛好有一條界線在 limit 時兩者相等。"""
    n = row[-1]
    lo = max((c for b, c in zip(buckets, row) if b <= limit), default=0)
    hi = min((c for b, c in zip(buckets, row) if b >= limit), default=n)
    return lo / n, hi / n


def days(rng, n=20000):
    night = draw(rng, int(n * 0.6), 0.32, 0.4) + draw(rng, n - int(n * 0.6), 7, 0.45)
    return {"平常的晚上": draw(rng, n, 0.32, 0.4), "INC-03 那晚（付安變慢）": night}


def main():
    for title, xs in days(random.Random(3)).items():
        print(f"[{title}] {len(xs):,} 筆　真的 p95 {pct(xs, 95):.2f} 秒、p99 {pct(xs, 99):.1f} 秒、"
              f"{LIMIT} 秒內 {sum(x <= LIMIT for x in xs) / len(xs):.1%}")
        print("  " + "".join(pad(h, w, i > 0) for i, (h, w) in enumerate((
            ("桶", 16), ("界線數", 8), ("p95", 8), ("p99", 8), (f"{LIMIT} 秒內的比例", 20)))))
        for name, b in SETS.items():
            row = hist(xs, b)
            lo, hi = within(row, b, LIMIT)
            cells = (name, len(b), f"{q(row, 0.95, b):.2f}", f"{q(row, 0.99, b):.1f}",
                     f"{lo:.1%}" if lo == hi else f"{lo:.1%}～{hi:.1%}")
            print("  " + "".join(pad(str(c), w, i > 0) for i, (c, w) in enumerate(zip(cells, (16, 8, 8, 8, 20)))))


if __name__ == "__main__":
    main()
