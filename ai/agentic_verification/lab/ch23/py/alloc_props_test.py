from hypothesis import given, strategies as st

from fixed import allocate_fixed
from tabsplit.allocate import allocate
from tabsplit.money import Money


def shares(total: int, ws: list[int]) -> list[int]:  # 把 tabsplit 的 Money 版轉成整數
    return [m.minor for m in allocate(Money(total, "USD"), ws)]


totals = st.integers(-10**6, 10**6)
weights = st.lists(st.integers(0, 5), min_size=1, max_size=8).filter(lambda ws: sum(ws) > 0)


def fair(ws: list[int], out: list[int]) -> bool:  # 同權重的人最多差 1
    return all(abs(out[i] - out[j]) <= 1
               for i in range(len(ws)) for j in range(len(ws)) if ws[i] == ws[j])


@given(totals, weights)
def test_sum_tabsplit(total, ws):
    assert sum(shares(total, ws)) == total


@given(totals, weights)
def test_fair_tabsplit(total, ws):
    assert fair(ws, shares(total, ws))


@given(totals, weights)
def test_sum_and_fair_fixed(total, ws):
    out = allocate_fixed(total, ws)
    assert sum(out) == total and fair(ws, out)
