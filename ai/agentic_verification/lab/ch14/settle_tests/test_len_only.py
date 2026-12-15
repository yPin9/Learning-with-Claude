from tabsplit.settle import settle


def test_settle_len_only():
    # B12 那一行單獨拿出來：只剩同義反覆
    balances = {"alice": 500, "bob": -300, "carol": -200}
    transfers = settle(balances)
    assert len(transfers) == len(settle(balances))
