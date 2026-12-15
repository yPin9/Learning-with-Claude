"""Ch 13：用 syrupy 把 tabsplit 目前的行為拍成 snapshot。

這個檔案會被 run.sh 複製進 tabsplit 副本的 tests/ 底下執行；snapshot 存在旁邊的 __snapshots__/test_snap.ambr。
注意：這裡沒有任何一行寫著「正確答案是什麼」——期望值全部來自第一次執行時的實作輸出。
"""

import pytest

from tabsplit.allocate import allocate
from tabsplit.money import Money
from tabsplit.parse import parse_line
from tabsplit.settle import settle

ALLOCATE_CASES = [
    (900, [1, 1, 1]),
    (1000, [3, 1]),
    (7, [1, 1]),
    (1001, [1, 1, 1]),
    (-10, [1, 1, 1]),
    (5, [1, 1, 1, 1, 1, 1]),
    (10, [1, 1, 1, 1, 1, 1]),
    (100, [1, 2, 3]),
]


def case_id(case: tuple[int, list[int]]) -> str:
    total, weights = case
    return f"{total}_w{'-'.join(map(str, weights))}"   # 例：1001_w1-1-1


@pytest.mark.parametrize("case", ALLOCATE_CASES, ids=case_id)
def test_allocate(case, snapshot):
    total, weights = case
    assert [s.minor for s in allocate(Money(total, "USD"), weights)] == snapshot


SETTLE_CASES = {
    "three": {"alice": 500, "bob": -300, "carol": -200},
    "pairs": {"a": 100, "b": -100, "c": 50, "d": -50},
}


@pytest.mark.parametrize("name", list(SETTLE_CASES))
def test_settle(name, snapshot):
    assert [(t.src, t.dst, t.minor) for t in settle(SETTLE_CASES[name])] == snapshot


LINES = [
    "alice paid 12.50 USD for alice,bob,carol",
    "alice paid 12.50 USD for alice, bob",
    "alice paid 3 USD",
]


@pytest.mark.parametrize("line", LINES, ids=["basic", "space", "no-for"])
def test_parse_line(line, snapshot):
    e = parse_line(line)
    assert (e.payer, str(e.amount), e.weights) == snapshot
