from tabsplit.parse import parse_line


def test_names_are_stripped():
    e = parse_line("alice paid 9 USD for alice, bob, carol")
    assert e.weights == {"alice": 1, "bob": 1, "carol": 1}
