# 同一組輸入，把同義反覆那行換成規格 2、3 的真斷言——只換斷言，不換輸入。
from tabsplit.settle import settle


def test_settle_balances_out():
    balances = {"alice": 500, "bob": -300, "carol": -200}
    transfers = settle(balances)
    after = dict(balances)
    for t in transfers:
        after[t.src] += t.minor
        after[t.dst] -= t.minor
    assert all(v == 0 for v in after.values())          # 規格 1
    assert all(t.minor > 0 for t in transfers)           # 規格 2
    assert len(transfers) <= 3 - 1                       # 規格 3：三個非零淨額
