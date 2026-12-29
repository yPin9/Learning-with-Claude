"""同一張加權評分表，把權重晃一晃，看第一名換幾次。
分數與權重是虛構案例裡阿倫填的（ch31/aluns_sheet.csv），1 到 5 分，越高越好。"""
import csv
import random
import sys

sys.path.insert(0, ".")
from sdlab import case
from sdlab.stats import table

N = 10_000


def load(path="ch31/aluns_sheet.csv"):
    with open(path, encoding="utf-8", newline="") as f: rows = list(csv.DictReader(f))
    if not rows: raise ValueError(f"{path} 沒有任何評分項目")
    options = [k for k in rows[0] if k not in ("criterion", "weight", "group", "evidence")]
    for r in rows:
        r["weight"] = float(r["weight"])
        for o in options: r[o] = float(r[o])
    return rows, options


def total(rows, option, weights=None):
    w = weights or [r["weight"] for r in rows]
    return sum(x * r[option] for x, r in zip(w, rows)) / sum(w)


def winners(rows, options, draw, rng):
    """draw(rng, row) 給一個權重；回傳每個選項得第一的比例。"""
    count = dict.fromkeys(options, 0)
    for _ in range(N):
        w = [draw(rng, r) for r in rows]; count[max(options, key=lambda o: total(rows, o, w))] += 1
    return {o: c / N for o, c in count.items()}


def main():
    rows, options = load(); rng = random.Random(case.SEED)
    print("[原表] " + "、".join(f"{o} {total(rows, o):.2f}" for o in options))
    tests = [("每個權重上下晃 20%", lambda g, r: r["weight"] * g.uniform(.8, 1.2)),
             ("每個權重上下晃 50%", lambda g, r: r["weight"] * g.uniform(.5, 1.5)),
             ("權重完全不管，5 到 30 隨便給", lambda g, r: g.uniform(5, 30))]
    table([(name, *(f"{s:.0%}" for s in winners(rows, options, d, rng).values())) for name, d in tests],
          [f"{N:,} 次裡得第一的比例", *options], right=(1, 2, 3))


if __name__ == "__main__": main()
