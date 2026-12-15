# 和 tabsplit 原本的 tests/test_settle.py 一模一樣，只刪掉最後那行同義反覆的斷言（B12）。
from tabsplit.settle import settle


def test_settle_balances_out():
    balances = {"alice": 500, "bob": -300, "carol": -200}
    after = dict(balances)
    for t in settle(balances):
        after[t.src] += t.minor
        after[t.dst] -= t.minor
    assert all(v == 0 for v in after.values())
