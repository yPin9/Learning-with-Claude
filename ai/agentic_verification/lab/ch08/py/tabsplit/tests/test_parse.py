from tabsplit.money import Money
from tabsplit.parse import parse_line


def test_parse_basic():
    e = parse_line("alice paid 12.50 USD for alice,bob,carol")
    assert e.payer == "alice"
    assert e.amount == Money(1250, "USD")
    assert e.weights == {"alice": 1, "bob": 1, "carol": 1}


def test_parse_weights():
    e = parse_line("bob paid 3000 JPY for alice*2,bob")
    assert e.weights == {"alice": 2, "bob": 1}
