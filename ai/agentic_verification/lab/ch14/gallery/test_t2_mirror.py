from tabsplit.allocate import allocate
from tabsplit.money import Money


def test_uneven_split_matches_formula():
    # 型態 2：鏡像。在測試裡把實作的演算法重寫一次，算出期望值
    total, weights = 1001, [1, 1, 1]
    expected = [total * w // sum(weights) for w in weights]
    expected[0] += total - sum(expected)
    assert [s.minor for s in allocate(Money(total, "USD"), weights)] == expected
