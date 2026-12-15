import pytest

from tabsplit.settle import Transfer, settle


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


def test_rejects_unbalanced_input():
    with pytest.raises(ValueError, match="sum to zero"):
        settle({"alice": 500, "bob": -300})


def test_empty_balances_yield_no_transfers():
    assert settle({}) == []


def test_creditor_exhausted_before_debtor_is_cleared():
    # alice 欠 500，bob 收 300、carol 收 200：bob 先收滿，alice 還欠 carol
    transfers = settle({"alice": -500, "bob": 300, "carol": 200})
    assert transfers == [Transfer("alice", "bob", 300), Transfer("alice", "carol", 200)]
