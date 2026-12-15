"""Ch 15 踩雷示範：property 寫對了，產生器卻讓它找不到 bug（或根本跑不起來）。"""

from hypothesis import given
from hypothesis import strategies as st

from tabsplit.allocate import allocate
from tabsplit.money import Money
from tabsplit.settle import settle


def fair(minor: int, ws: list[int]) -> None:
    shares = allocate(Money(minor, "USD"), ws)
    for w in set(ws):
        group = [s.minor for s, wi in zip(shares, ws) if wi == w]
        assert max(group) - min(group) <= 1, (w, group)


# 雷 1：最多兩個人。兩個人時零頭最多 1，B1 永遠不會超過「差 1」
@given(
    st.integers(min_value=-1_000_000, max_value=1_000_000),
    st.lists(st.integers(min_value=1, max_value=10), min_size=1, max_size=2),
)
def test_narrow_two_people(minor: int, ws: list[int]) -> None:
    fair(minor, ws)


# 雷 2：先隨便產生淨額表，再用 filter 留下「總和為 0」的，幾乎全部被丟掉
@given(
    st.dictionaries(st.text(min_size=1, max_size=3), st.integers(-1000, 1000), min_size=2).filter(
        lambda b: sum(b.values()) == 0
    )
)
def test_filter_too_much(b: dict[str, int]) -> None:
    assert all(t.minor > 0 for t in settle(b))
