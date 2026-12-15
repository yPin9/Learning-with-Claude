from tabsplit.money import Money, parse_amount


def test_parse_usd():
    assert parse_amount("12.50", "USD") == Money(1250, "USD")


def test_parse_jpy():
    assert parse_amount("3000", "JPY") == Money(3000, "JPY")


def test_str():
    assert str(Money(1250, "USD")) == "12.50 USD"
    assert str(Money(-5, "KWD")) == "-0.005 KWD"
