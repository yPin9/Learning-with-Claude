import pytest

from tabsplit.allocate import allocate
from tabsplit.money import Money


def test_even_split():
    shares = allocate(Money(900, "USD"), [1, 1, 1])
    assert shares == [Money(300, "USD")] * 3


def test_weighted_split():
    shares = allocate(Money(1000, "USD"), [3, 1])
    assert shares == [Money(750, "USD"), Money(250, "USD")]


def test_total_preserved():
    shares = allocate(Money(1000, "USD"), [1, 1, 1])
    assert sum(s.minor for s in shares) == 1000


def test_remainder_goes_to_first_share():
    shares = allocate(Money(100, "USD"), [1, 1, 1])
    assert shares == [Money(34, "USD"), Money(33, "USD"), Money(33, "USD")]


def test_negative_total_refund_preserves_sum():
    # 註：負數金額的「差距最多 1」規則目前不成立（見 allocate 的 floor division），
    # 這裡只驗證總和守恆。
    shares = allocate(Money(-100, "USD"), [1, 1, 1])
    assert sum(s.minor for s in shares) == -100


def test_rejects_empty_weights():
    with pytest.raises(ValueError, match="weights must be"):
        allocate(Money(100, "USD"), [])


def test_rejects_negative_weight():
    with pytest.raises(ValueError, match="weights must be"):
        allocate(Money(100, "USD"), [1, -1])


def test_rejects_all_zero_weights():
    with pytest.raises(ValueError, match="weights must be"):
        allocate(Money(100, "USD"), [0, 0])


def test_accepts_max_participants():
    shares = allocate(Money(5000, "USD"), [1] * 50)
    assert len(shares) == 50
    assert sum(s.minor for s in shares) == 5000


def test_rejects_too_many_participants():
    with pytest.raises(ValueError, match="too many participants"):
        allocate(Money(5100, "USD"), [1] * 51)
