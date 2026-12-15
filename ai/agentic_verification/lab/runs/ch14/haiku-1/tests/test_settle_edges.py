import pytest

from tabsplit.settle import Transfer, settle


def _apply(balances, transfers):
    after = dict(balances)
    for t in transfers:
        after[t.src] += t.minor
        after[t.dst] -= t.minor
    return after


def test_unbalanced_rejected():
    with pytest.raises(ValueError, match="sum to zero"):
        settle({"alice": 100, "bob": -50})


def test_empty_balances_no_transfers():
    assert settle({}) == []


def test_all_zero_balances_no_transfers():
    assert settle({"alice": 0, "bob": 0}) == []


def test_creditor_exhausted_before_debtor_moves_to_next_creditor():
    # bob owes 300; alice is owed 200 (exhausted first), dave is owed 100.
    balances = {"alice": 200, "dave": 100, "bob": -300}
    transfers = settle(balances)
    assert transfers == [
        Transfer("bob", "alice", 200),
        Transfer("bob", "dave", 100),
    ]
    assert all(v == 0 for v in _apply(balances, transfers).values())


def test_every_transfer_positive_and_within_bound():
    balances = {"a": 500, "b": 300, "c": -200, "d": -400, "e": -200}
    transfers = settle(balances)
    assert all(t.minor > 0 for t in transfers)
    assert len(transfers) <= 5 - 1  # 5 non-zero balances => at most 4 transfers
    assert all(v == 0 for v in _apply(balances, transfers).values())
