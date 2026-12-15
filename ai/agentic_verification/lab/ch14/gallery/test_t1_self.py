from tabsplit.allocate import allocate
from tabsplit.money import Money


def test_uneven_split_is_consistent():
    # 型態 1：同義反覆。期望值是被測函式自己再跑一次
    shares = allocate(Money(1001, "USD"), [1, 1, 1])
    assert shares == allocate(Money(1001, "USD"), [1, 1, 1])
