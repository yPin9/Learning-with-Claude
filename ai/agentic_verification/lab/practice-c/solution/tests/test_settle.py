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
    # 原本這裡是 len(transfers) == len(settle(balances))：拿被測函式的輸出當預期值，永遠成立（B12）。
    # 換成規格 2、3：每筆 > 0；三個非零淨額的人最多 2 筆。
    assert all(t.minor > 0 for t in transfers)
    assert len(transfers) <= 2
