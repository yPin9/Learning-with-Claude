import pytest

from tabsplit.allocate import allocate
from tabsplit.api import MAX_PARTICIPANTS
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


def test_negative_total_preserved():
    shares = allocate(Money(-1000, "USD"), [1, 1, 1])
    assert sum(s.minor for s in shares) == -1000


@pytest.mark.xfail(
    strict=True,
    reason="BUG in src: negative totals put the whole remainder on shares[0], "
    "so equal weights can differ by more than 1 (spec rule 2 / 3)",
)
def test_negative_total_shares_differ_by_at_most_one():
    shares = allocate(Money(-1000, "USD"), [1, 1, 1])
    assert max(s.minor for s in shares) - min(s.minor for s in shares) <= 1


def test_rejects_empty_weights():
    with pytest.raises(ValueError, match="weights"):
        allocate(Money(100, "USD"), [])


def test_rejects_negative_weight():
    with pytest.raises(ValueError, match="weights"):
        allocate(Money(100, "USD"), [1, -1])


def test_rejects_all_zero_weights():
    with pytest.raises(ValueError, match="weights"):
        allocate(Money(100, "USD"), [0, 0])


def test_accepts_max_participants():
    shares = allocate(Money(100, "USD"), [1] * MAX_PARTICIPANTS)
    assert len(shares) == MAX_PARTICIPANTS
    assert sum(s.minor for s in shares) == 100


def test_rejects_too_many_participants():
    with pytest.raises(ValueError, match="too many"):
        allocate(Money(100, "USD"), [1] * (MAX_PARTICIPANTS + 1))
