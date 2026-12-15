import pytest

from tabsplit.allocate import allocate
from tabsplit.api import MAX_PARTICIPANTS
from tabsplit.money import Money


def test_empty_weights_rejected():
    with pytest.raises(ValueError, match="weights"):
        allocate(Money(100, "USD"), [])


def test_negative_weight_rejected():
    with pytest.raises(ValueError, match="weights"):
        allocate(Money(100, "USD"), [2, -1, 1])


def test_all_zero_weights_rejected():
    with pytest.raises(ValueError, match="weights"):
        allocate(Money(100, "USD"), [0, 0])


def test_zero_weight_participant_gets_nothing():
    shares = allocate(Money(1000, "USD"), [0, 1])
    assert shares == [Money(0, "USD"), Money(1000, "USD")]


def test_too_many_participants_rejected():
    with pytest.raises(ValueError, match="too many"):
        allocate(Money(100, "USD"), [1] * (MAX_PARTICIPANTS + 1))


def test_max_participants_allowed():
    shares = allocate(Money(100, "USD"), [1] * MAX_PARTICIPANTS)
    assert sum(s.minor for s in shares) == 100
    assert len(shares) == MAX_PARTICIPANTS


def test_negative_total_preserved():
    shares = allocate(Money(-100, "USD"), [1, 1, 1])
    assert sum(s.minor for s in shares) == -100


@pytest.mark.xfail(
    strict=True,
    reason="BUG in allocate: floor division with negative total gives shares "
    "-32,-34,-34 (spread 2), violating spec rule 2 for refunds",
)
def test_negative_total_equal_weights_spread_within_one():
    shares = allocate(Money(-100, "USD"), [1, 1, 1])
    assert max(s.minor for s in shares) - min(s.minor for s in shares) <= 1
