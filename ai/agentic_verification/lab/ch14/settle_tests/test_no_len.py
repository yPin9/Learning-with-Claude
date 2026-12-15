from tabsplit.settle import settle


def test_settle_balances_out():
    # 原本的 test_settle.py 拿掉最後那行 len 比較，其餘一字不改
    balances = {"alice": 500, "bob": -300, "carol": -200}
    after = dict(balances)
    for t in settle(balances):
        after[t.src] += t.minor
        after[t.dst] -= t.minor
    assert all(v == 0 for v in after.values())
