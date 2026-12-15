"""練習 C 參考解答：fx.convert 對 Ch 20 的 Decimal 參考實作（tests/ref_fx.py，原封不動）做差分。

參考實作的有效範圍：prec=100，中間值不精確就丟 Inexact（Ch 20）。產生器的範圍（金額 13 位、匯率 6 位小數）
遠在這之內；萬一超出，Inexact 代表「參考實作沒辦法作證」，用 reject() 丟掉這個輸入，不當成差異。
規格歧義（Ch 16、Ch 20）：同幣別、rate != 1 時規格沒定義，所以同幣別只比 rate == 1。
"""

from decimal import Decimal, Inexact

from hypothesis import given, reject
from hypothesis import strategies as st
from ref_fx import ref_convert

from tabsplit.fx import convert
from tabsplit.money import Money

CUR = st.sampled_from(["USD", "EUR", "JPY", "KWD"])
MINOR = st.integers(min_value=-10**12, max_value=10**12)
RATE = st.decimals(min_value=Decimal("0.000001"), max_value=Decimal(10000), places=6)


def reference(minor: int, frm: str, to: str, rate: Decimal) -> Money:
    try:
        return Money(ref_convert(minor, frm, to, rate), to)
    except Inexact:
        reject()


@given(MINOR, CUR, CUR, RATE)
def test_F1_diff_cross_currency(minor, frm, to, rate):
    """F1：不同幣別時，和參考實作逐一相等（五成雙、精確十進位）。"""
    if frm == to:
        reject()
    assert convert(Money(minor, frm), to, rate) == reference(minor, frm, to, rate)


@given(MINOR, CUR)
def test_F2x_diff_same_currency_rate_1(minor, cur):
    """同幣別只比 rate == 1：兩種讀法在這裡答案相同。"""
    assert convert(Money(minor, cur), cur, Decimal(1)) == reference(minor, cur, cur, Decimal(1))
