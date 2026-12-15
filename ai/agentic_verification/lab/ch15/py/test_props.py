"""Ch 15：tabsplit 的 property-based tests（Hypothesis）。

在 lab/ch15/tabsplit/（副本）上跑；PYTHONPATH 由 run.sh 指到副本的 src/。
"""

from hypothesis import given
from hypothesis import strategies as st

from tabsplit.allocate import allocate
from tabsplit.money import Money
from tabsplit.settle import settle

# 產生器（strategy）：描述「輸入長什麼樣子」，不是列舉輸入
amounts = st.integers(min_value=-1_000_000, max_value=1_000_000)
weights = st.lists(st.integers(min_value=0, max_value=10), min_size=1, max_size=50).filter(
    lambda ws: sum(ws) > 0
)


@given(amounts, weights)
def test_total_preserved(minor: int, ws: list[int]) -> None:
    """規格 1：分出去的總和等於原金額。"""
    shares = allocate(Money(minor, "USD"), ws)
    assert sum(s.minor for s in shares) == minor


@given(amounts, weights)
def test_equal_weights_differ_by_at_most_one(minor: int, ws: list[int]) -> None:
    """規格 2、3：權重相同的人最多差 1 個最小單位（負數也一樣）。"""
    shares = allocate(Money(minor, "USD"), ws)
    for w in set(ws):
        group = [s.minor for s, wi in zip(shares, ws) if wi == w]
        assert max(group) - min(group) <= 1, (w, group)


# 淨額表：先隨機產生前 N 個人，最後一個人補上「讓總和歸零」的金額
balances = st.lists(st.integers(min_value=-1000, max_value=1000), min_size=1, max_size=8).map(
    lambda xs: {f"p{i}": v for i, v in enumerate([*xs, -sum(xs)])}
)


def apply(b: dict[str, int], transfers) -> dict[str, int]:
    after = dict(b)
    for t in transfers:
        after[t.src] += t.minor
        after[t.dst] -= t.minor
    return after


@given(balances)
def test_settle_balances_out(b: dict[str, int]) -> None:
    """settle 規格 1：轉完之後每個人都歸零。"""
    assert all(v == 0 for v in apply(b, settle(b)).values())


@given(balances)
def test_settle_at_most_n_minus_1(b: dict[str, int]) -> None:
    """settle 規格 3：筆數不超過「非零淨額人數 - 1」。"""
    nonzero = sum(1 for v in b.values() if v != 0)
    assert len(settle(b)) <= max(nonzero - 1, 0)


@given(balances)
def test_settle_every_transfer_positive(b: dict[str, int]) -> None:
    """settle 規格 2：每筆轉帳金額都大於 0。"""
    for t in settle(b):
        assert t.minor > 0, t
