"""平台隊試了兩週的規則：自填占比一半以上的變更要兩個人看。填的數字有沒有變？"""
import sys
from datetime import datetime as D, timedelta
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from ellab.data import between, rows
from ellab.stats import wilson

START, WEEKS = D(2026, 11, 30), 2


def count(a, b):
    x = [p for p in between(rows("prs"), "opened", a, b) if p["team"] == "平台隊"]
    return sum(p["ai_share"] >= .5 for p in x), len(x)


if __name__ == "__main__":
    k0, n0 = count(START - timedelta(weeks=6), START)
    k1, n1 = count(START, START + timedelta(weeks=WEEKS))
    for name, k, n in (("試行前六週", k0, n0), ("試行兩週", k1, n1)):
        lo, hi = wilson(k, n)
        print(f"[{name}] 自填一半以上 {k}/{n}＝{k / n:.0%}（{lo:.0%}～{hi:.0%}）")
    r = np.random.default_rng(29)
    luck = np.mean(r.hypergeometric(k0 + k1, n0 + n1 - k0 - k1, n1, 200_000) <= k1)
    print(f"[運氣] 規則沒有任何作用時，這兩週仍有 {luck:.0%} 的機會只看到 {k1} 個以下")
