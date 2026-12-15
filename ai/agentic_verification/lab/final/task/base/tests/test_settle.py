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
    # 規格 2、3：每筆大於 0；三個非零淨額 → 最多 2 筆
    assert all(t.minor > 0 for t in transfers)
    assert len(transfers) <= 2
