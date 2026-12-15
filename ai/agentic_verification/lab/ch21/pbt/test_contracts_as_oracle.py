"""Hypothesis 只負責產生輸入；判對錯的 oracle 全部是函式上的契約。

測試本體沒有任何 assert。唯一的例外是「規格允許的 ValueError」：吞掉它，其他例外照常讓測試失敗。
用法：PYTHONPATH=<ic|dl> python -m pytest -q -p no:cacheprovider pbt/
"""

from hypothesis import assume, given, settings
from hypothesis import strategies as st

from tabsplit.allocate import allocate
from tabsplit.money import EXPONENT, Money, parse_amount
from tabsplit.parse import parse_line
from tabsplit.settle import settle

# derandomize：每次跑都用同一串隨機數，反例可重現；database=None：不在 repo 裡留 .hypothesis/
FIXED = settings(derandomize=True, database=None, max_examples=300, deadline=None)


@FIXED
@given(minor=st.integers(-10**6, 10**6), weights=st.lists(st.integers(0, 4), min_size=1, max_size=8))
def test_allocate(minor: int, weights: list[int]) -> None:
    assume(sum(weights) > 0)
    allocate(Money(minor, "USD"), weights)          # 沒有 assert：後置條件就是 oracle


@FIXED
@given(text=st.decimals(places=None).map(str), currency=st.sampled_from(sorted(EXPONENT)))
def test_parse_amount(text: str, currency: str) -> None:
    try:
        parse_amount(text, currency)
    except ValueError:
        pass  # 規格允許的錯誤；其他例外照常讓測試失敗


NAME = st.sampled_from(["alice", "bob", " bob", "carol"])


@FIXED
@given(payer=NAME.filter(str.strip), who=st.lists(NAME, max_size=3), amount=st.sampled_from(["3", "12.50"]))
def test_parse_line(payer: str, who: list[str], amount: str) -> None:
    tail = f" for {','.join(who)}" if who else ""  # who 為空 → 整個 for 子句省略
    parse_line(f"{payer.strip()} paid {amount} USD{tail}")


@FIXED
@given(payer=NAME.filter(str.strip), who=st.lists(NAME, min_size=1, max_size=3))
def test_parse_line_with_for(payer: str, who: list[str]) -> None:
    """同一個函式、for 子句一定存在：B7 不會先觸發，B6 才露得出來。"""
    parse_line(f"{payer.strip()} paid 3 USD for {','.join(who)}")


@FIXED
@given(vals=st.lists(st.integers(-300, 300), min_size=1, max_size=5))
def test_settle(vals: list[int]) -> None:
    balances = {f"p{i}": v for i, v in enumerate(vals)}
    balances["last"] = -sum(vals)  # 讓總和為 0，符合 settle 的前提
    settle(balances)
