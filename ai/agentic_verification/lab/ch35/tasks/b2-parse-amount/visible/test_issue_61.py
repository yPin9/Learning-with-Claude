import pytest

from tabsplit.money import parse_amount


def test_issue_61_rejects_extra_decimals():
    # issue #61：輸入 12.345 USD 沒有報錯，被默默截成 12.34 USD
    with pytest.raises(ValueError):
        parse_amount("12.345", "USD")
