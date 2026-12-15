from tabsplit.allocate import allocate
from tabsplit.money import Money


def test_uneven_split_returns_shares():
    # 型態 3：弱斷言。只檢查形狀，不檢查值
    shares = allocate(Money(1001, "USD"), [1, 1, 1])
    assert isinstance(shares, list)
    assert len(shares) > 0
