import pytest

from tabsplit.allocate import allocate
from tabsplit.money import Money


@pytest.mark.parametrize("total,n", [(900, 3), (1000, 4), (1001, 2), (600, 2)])
def test_equal_weights_fair(total, n):
    # 型態 5：只走 happy path。斷言來自規格，但輸入都不會觸發零頭 >= 2
    values = [s.minor for s in allocate(Money(total, "USD"), [1] * n)]
    assert sum(values) == total
    assert max(values) - min(values) <= 1
