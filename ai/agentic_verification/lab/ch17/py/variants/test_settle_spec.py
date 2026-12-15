# 把 settle docstring 的三條規格逐條寫成斷言，並換幾組會走到不同分支的輸入。
# 刻意避開「同一步雙方同時歸零」的輸入——那會踩到 B5，讓原始程式碼就先紅燈。
import pytest

from tabsplit.settle import settle

CASES = [
    {"alice": 500, "bob": -300, "carol": -200},            # 原本那組：一個債權人
    {"a": 700, "b": 300, "c": -600, "d": -400},            # 兩個債權人：會走到 elif 分支
    {"a": 1, "b": 2, "c": -3},                              # 金額 1：抓 `> 0` 改成 `> 1` 這類邊界
    {"a": -1, "b": 1},
    {"a": 5, "z": 0, "b": -5},                              # 淨額為 0 的人：不該出現在任何轉帳裡
    {"a": 5, "b": 4, "c": 3, "d": -12},                     # 三個債權人：j 要一路走到底
]


def check_spec(balances: dict[str, int]) -> None:
    transfers = settle(balances)
    after = dict(balances)
    for t in transfers:
        after[t.src] += t.minor
        after[t.dst] -= t.minor
    assert all(v == 0 for v in after.values())                       # 規格 1
    assert all(t.minor > 0 for t in transfers)                        # 規格 2
    nonzero = sum(1 for v in balances.values() if v != 0)
    assert len(transfers) <= max(nonzero - 1, 0)                      # 規格 3


@pytest.mark.parametrize("balances", CASES)
def test_settle_spec(balances):
    check_spec(balances)


def test_settle_rejects_unbalanced():
    with pytest.raises(ValueError, match="sum to zero"):
        settle({"a": 1})
