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
