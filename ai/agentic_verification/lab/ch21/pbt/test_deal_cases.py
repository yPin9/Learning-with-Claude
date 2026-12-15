"""deal.cases：從型別註記產生輸入、用 deal 契約判對錯。補上自訂策略之後才找得到 bug。

用法：PYTHONPATH=dl python -m pytest -q -p no:cacheprovider pbt/test_deal_cases.py
"""

import deal
from hypothesis import strategies as st

from tabsplit.allocate import allocate
from tabsplit.money import EXPONENT, Money, parse_amount
from tabsplit.settle import settle

CUR = st.sampled_from(sorted(EXPONENT))


# 型別註記是 Money / list[int]；Money 的 currency 若用預設的 st.text() 產生，建構時就會丟 ValueError
@deal.cases(allocate, seed=0, count=300, kwargs={
    "total": st.builds(Money, st.integers(-10**6, 10**6), CUR),
    "weights": st.lists(st.integers(0, 4), min_size=1, max_size=8),
})
def test_allocate(case: deal.TestCase) -> None:
    case()  # @deal.raises(ValueError) 列出的例外會被 case() 吞掉；契約違反照常丟出


@deal.cases(parse_amount, seed=0, count=300, kwargs={
    "text": st.decimals(places=None).map(str),  # 預設的 st.text() 幾乎全是非數字字串
    "currency": CUR,
})
def test_parse_amount(case: deal.TestCase) -> None:
    case()


@deal.cases(settle, seed=0, count=300, kwargs={
    "balances": st.lists(st.integers(-300, 300), min_size=1, max_size=5).map(
        lambda vs: {**{f"p{i}": v for i, v in enumerate(vs)}, "last": -sum(vs)}),
})
def test_settle(case: deal.TestCase) -> None:
    case()
