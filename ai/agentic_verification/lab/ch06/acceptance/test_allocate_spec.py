"""保留題（held-out acceptance）：放在 agent 工作區之外，只由 outer loop 執行。
逐條對應 allocate.py docstring 的規格 1–3，輸入刻意挑「零頭不為 0」的金額。"""

import pytest

from tabsplit.allocate import allocate
from tabsplit.money import Money

CASES = [(1001, [1, 1, 1]), (1000, [1, 1, 1]), (7, [1, 1, 1, 1]), (-10, [1, 1, 1]), (-1001, [1, 1, 1])]


@pytest.mark.parametrize("minor,weights", CASES)
def test_rule1_total_preserved(minor, weights):
    shares = allocate(Money(minor, "USD"), weights)
    assert sum(s.minor for s in shares) == minor


@pytest.mark.parametrize("minor,weights", [c for c in CASES if c[0] > 0])
def test_rule2_equal_weights_differ_by_at_most_1(minor, weights):
    got = [s.minor for s in allocate(Money(minor, "USD"), weights)]
    assert max(got) - min(got) <= 1, got


@pytest.mark.parametrize("minor,weights", [c for c in CASES if c[0] < 0])
def test_rule3_negative_amounts(minor, weights):
    got = [s.minor for s in allocate(Money(minor, "USD"), weights)]
    assert sum(got) == minor and max(got) - min(got) <= 1, got
