import pytest

from tabsplit.allocate import allocate
from tabsplit.money import Money


@pytest.mark.parametrize("total,n", [(1001, 3), (-10, 3), (7, 4)])
def test_equal_weights_fair(total, n):
    # 對照組：斷言來自規格，輸入刻意挑「零頭 >= 2」的情況
    values = [s.minor for s in allocate(Money(total, "USD"), [1] * n)]
    assert sum(values) == total
    assert max(values) - min(values) <= 1
