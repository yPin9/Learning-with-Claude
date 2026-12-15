from tabsplit.allocate import allocate
from tabsplit.money import Money


def test_issue_42_remainder_is_spread():
    # issue #42：10.01 USD 平分給三個人，有一個人多拿了 2 cents
    shares = [s.minor for s in allocate(Money(1001, "USD"), [1, 1, 1])]
    assert sum(shares) == 1001
    assert max(shares) - min(shares) <= 1
