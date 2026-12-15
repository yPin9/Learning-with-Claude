from tabsplit.settle import settle


def test_no_zero_transfers():
    # issue #57：兩個人同時結清時，清單裡多出一筆 0 元轉帳（違反規格 2）
    balances = {"alice": 300, "bob": -300, "carol": 200, "dave": -200}
    transfers = settle(balances)
    assert all(t.minor > 0 for t in transfers)
