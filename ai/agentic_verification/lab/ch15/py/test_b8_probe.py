"""順手一試：parse_amount 的規格說「只能丟 ValueError」。同一個 property，換兩種產生器。"""

from hypothesis import given
from hypothesis import strategies as st

from tabsplit.money import parse_amount


def only_value_error(text: str) -> None:
    try:
        parse_amount(text, "USD")
    except ValueError:
        pass  # 規格允許的失敗方式；其他例外會讓測試失敗


@given(st.text())
def test_any_text(s: str) -> None:
    only_value_error(s)


@given(st.decimals())
def test_decimal_strings(d) -> None:
    only_value_error(str(d))
