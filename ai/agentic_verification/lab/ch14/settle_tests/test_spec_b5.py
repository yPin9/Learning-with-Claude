from tabsplit.settle import settle


def check_spec(balances: dict[str, int]) -> None:
    """settle.py docstring 的三條規格，逐條翻成判斷式。期望值全部來自規格，不來自 settle。"""
    transfers = settle(balances)
    after = dict(balances)
    for t in transfers:
        after[t.src] += t.minor
        after[t.dst] -= t.minor
    assert all(v == 0 for v in after.values()), "規格 1：轉完要歸零"
    assert all(t.minor > 0 for t in transfers), "規格 2：每筆 > 0"
    nonzero = sum(1 for v in balances.values() if v != 0)
    assert len(transfers) <= max(nonzero - 1, 0), "規格 3：筆數上限"


def test_original_input():
    check_spec({"alice": 500, "bob": -300, "carol": -200})


def test_two_pairs_zero_out_together():
    # a 和 b、c 和 d 剛好互相抵銷：第一筆轉帳讓債務人和債權人同時歸零
    check_spec({"a": 100, "b": -100, "c": 50, "d": -50})
