from unittest import mock

import tabsplit.allocate
from tabsplit.money import Money


def test_uneven_split_mocked():
    # 型態 4：過度 mock。把被測函式本身換掉，斷言檢查的是 mock 的回傳值
    fake = [Money(334, "USD"), Money(334, "USD"), Money(333, "USD")]
    with mock.patch.object(tabsplit.allocate, "allocate", return_value=fake):
        shares = tabsplit.allocate.allocate(Money(1001, "USD"), [1, 1, 1])
    assert [s.minor for s in shares] == [334, 334, 333]
