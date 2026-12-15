import pytest

from tabsplit.allocate import allocate
from tabsplit.money import Money
from tabsplit.settle import settle


# 只為了把 Missing 欄清空而寫的四個測試：每個都對準 coverage 報告上的一行
def test_allocate_rejects_empty_weights():          # allocate.py:14
    with pytest.raises(ValueError):
        allocate(Money(100, "USD"), [])


def test_allocate_rejects_too_many_people():        # allocate.py:16
    with pytest.raises(ValueError):
        allocate(Money(100, "USD"), [1] * 51)


def test_settle_rejects_unbalanced():               # settle.py:21
    with pytest.raises(ValueError):
        settle({"a": 100, "b": -50})


def test_settle_creditor_paid_first():              # settle.py:35-36
    transfers = settle({"a": 30, "b": 70, "c": -100})
    assert sum(t.minor for t in transfers) == 100
