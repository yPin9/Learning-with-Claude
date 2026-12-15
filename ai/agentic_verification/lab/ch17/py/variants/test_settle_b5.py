# 和 test_settle_spec.py 同一套規格斷言，只換成「第一步雙方同時歸零」的輸入。
from tabsplit.settle import settle


def test_settle_simultaneous_zero():
    balances = {"a": 300, "b": 300, "c": -300, "d": -300}
    transfers = settle(balances)
    assert all(t.minor > 0 for t in transfers), transfers          # 規格 2
