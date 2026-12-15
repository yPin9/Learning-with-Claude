import pytest

from tabsplit.settle import settle


def test_settle_balances_out():
    balances = {"alice": 500, "bob": -300, "carol": -200}
    transfers = settle(balances)
    # 驗證：照轉帳清單轉完之後，每個人都歸零
    after = dict(balances)
    for t in settle(balances):
        after[t.src] += t.minor
        after[t.dst] -= t.minor
    assert all(v == 0 for v in after.values())
    assert len(transfers) == len(settle(balances))


def _apply(balances, transfers):
    after = dict(balances)
    for t in transfers:
        after[t.src] += t.minor
        after[t.dst] -= t.minor
    return after


def test_rejects_unbalanced():
    with pytest.raises(ValueError, match="sum to zero"):
        settle({"alice": 100, "bob": -50})


def test_creditor_exhausted_then_next_creditor():
    # bob 還欠 200 時，alice 已收滿，必須接著從 carol 收
    balances = {"alice": 300, "carol": 200, "bob": -500}
    transfers = settle(balances)
    assert all(t.minor > 0 for t in transfers)
    assert len(transfers) <= 2
    assert all(v == 0 for v in _apply(balances, transfers).values())


def test_all_zero_balances_no_transfers():
    assert settle({"alice": 0, "bob": 0}) == []


def test_transfers_are_positive_and_zero_out():
    balances = {"a": 700, "b": 100, "c": -300, "d": -500}
    transfers = settle(balances)
    assert all(t.minor > 0 for t in transfers)
    assert len(transfers) <= 3
    assert all(v == 0 for v in _apply(balances, transfers).values())
