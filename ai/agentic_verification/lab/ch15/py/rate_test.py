"""同一個 property、同樣 max_examples=100，換 50 個 seed，各有幾次抓到？

用法：python rate_test.py [seed 數量，預設 50]
檔名刻意以 _test 結尾：Hypothesis 不會從「看起來像測試」的檔案收集常數（見本章「底層機制」）。
不用資料庫（database=None），每個 seed 都是從零開始找。
"""

import sys

from hypothesis import given, seed, settings
from hypothesis import strategies as st

from tabsplit.allocate import allocate
from tabsplit.money import Money
from tabsplit.settle import settle

amounts = st.integers(min_value=-1_000_000, max_value=1_000_000)
weights = st.lists(st.integers(min_value=0, max_value=10), min_size=1, max_size=50).filter(
    lambda ws: sum(ws) > 0
)
balances = st.lists(st.integers(min_value=-1000, max_value=1000), min_size=1, max_size=8).map(
    lambda xs: {f"p{i}": v for i, v in enumerate([*xs, -sum(xs)])}
)
# 對照：把淨額的範圍縮小到 -3..3，讓「兩個人剛好同時歸零」容易發生
small_balances = st.lists(st.integers(min_value=-3, max_value=3), min_size=1, max_size=8).map(
    lambda xs: {f"p{i}": v for i, v in enumerate([*xs, -sum(xs)])}
)


def b1(minor: int, ws: list[int]) -> None:
    shares = allocate(Money(minor, "USD"), ws)
    for w in set(ws):
        group = [s.minor for s, wi in zip(shares, ws) if wi == w]
        assert max(group) - min(group) <= 1


def b5(b: dict[str, int]) -> None:
    assert all(t.minor > 0 for t in settle(b))


CASES = {
    "B1 公平性（amounts, weights）": (b1, (amounts, weights)),
    "B5 每筆 > 0（淨額 -1000..1000）": (b5, (balances,)),
    "B5 每筆 > 0（淨額 -3..3）": (b5, (small_balances,)),
}


def found(fn, strategies, s: int) -> bool:
    test = seed(s)(settings(database=None, max_examples=100)(given(*strategies)(fn)))
    try:
        test()
    except AssertionError:
        return True
    return False


def main() -> None:
    n = int(sys.argv[1]) if len(sys.argv) > 1 else 50
    for name, (fn, strategies) in CASES.items():
        hits = sum(found(fn, strategies, s) for s in range(n))
        print(f"{name}: {hits}/{n} 個 seed 抓到")


if __name__ == "__main__":
    main()
