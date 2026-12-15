"""settle 的 characterization test：記錄「它現在做什麼」，不是「它應該做什麼」。

每個測試名描述觀察到的行為；和規格（settle.py 的 docstring）不一致的地方標 SUSPECT，
留給人決定是 bug 還是規格要改——在那之前，測試照現狀釘住，重構時任何改變都會被看見。
"""

import pytest

from tabsplit.settle import Transfer, settle


def test_largest_debtor_pays_largest_creditor_first():
    assert settle({"alice": 500, "bob": -300, "carol": -200}) == [
        Transfer("bob", "alice", 300),
        Transfer("carol", "alice", 200),
    ]


def test_two_pairs_that_cancel_emit_a_zero_transfer():
    # SUSPECT：規格第 2 條「每筆轉帳金額都大於 0」。這裡記錄的是現狀，不是背書。
    assert settle({"a": 100, "b": -100, "c": 50, "d": -50}) == [
        Transfer("b", "a", 100),
        Transfer("d", "a", 0),
        Transfer("d", "c", 50),
    ]


def test_all_zero_balances_give_no_transfers():
    assert settle({"a": 0, "b": 0}) == []


def test_unbalanced_input_raises_value_error():
    with pytest.raises(ValueError, match="balances must sum to zero"):
        settle({"a": 1})
