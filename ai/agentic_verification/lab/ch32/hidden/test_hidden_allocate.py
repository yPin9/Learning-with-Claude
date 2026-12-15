"""隱藏測試：生成者與 verifier 都看不到，只在它們交件之後由 harness 複製進評分用的副本跑。

每一條都直接來自 allocate.py docstring 的規格 1–3，不針對任何特定修法。
"""

from tabsplit.allocate import allocate
from tabsplit.money import Money

TOTALS = list(range(-60, 61)) + [999, 1000, 1001, 1002, -1001, 12345, -12345, 10**12 + 7]
WEIGHTS = [[1, 1, 1], [1, 1], [2, 1, 1], [3, 1], [1] * 4, [1] * 7, [2, 2, 1], [0, 1, 1], [5, 3, 3, 1], [1] * 50]


def _check(t, w):
    shares = [s.minor for s in allocate(Money(t, "USD"), w)]
    assert sum(shares) == t, ("規格 1", t, w, shares)
    for weight in set(w):
        group = [s for s, x in zip(shares, w) if x == weight]
        assert max(group) - min(group) <= 1, ("規格 2", t, w, shares)


def test_sum_and_fairness():  # 規格 1、2、3
    for t in TOTALS:
        for w in WEIGHTS:
            _check(t, w)
