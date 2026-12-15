"""Hypothesis fuzz harness for tabsplit.parse.parse_line.

parse_line receives expense lines typed by users into a chat box, so it must
treat them as untrusted. The oracle has two parts:

1. Robustness: parse_line either returns an Expense or raises ValueError.
   Any other exception type (OverflowError, IndexError, ...) is a failure.
2. Exactness: when an amount is accepted, it must fit the currency's minor
   unit without being silently truncated (parse_amount's contract: extra
   decimal places must be rejected, not rounded or dropped).
"""

from decimal import Decimal, localcontext

from hypothesis import HealthCheck, given, settings
from hypothesis import strategies as st

from tabsplit.money import EXPONENT
from tabsplit.parse import parse_line

# Tokens that look like the real grammar plus the edge cases that matter for
# Decimal / int() parsing: signs, exponents, NaN/Infinity, Unicode digits,
# stray separators and whitespace variants.
TOKENS = [
    "alice", "bob", "carol", "paid", "paid", "for", " for ", " ", "  ", "\t",
    ",", "*", ".", "-", "+", "_", "e", "E", "e-2", "e5", "1e400", "1e-400",
    "NaN", "sNaN", "Infinity", "-Infinity", "0", "1", "2", "12", "12.50",
    "12.505", "0.001", "3000", "١٢", "٣", " ", "\x00", "\n",
    "USD", "JPY", "KWD", "EUR", "XXX", "usd",
]

AMOUNT_CHARS = "0123456789.-+eE_ ١"
amount_texts = st.one_of(
    st.sampled_from(TOKENS),
    st.from_regex(r"[+-]?[0-9]{1,6}(\.[0-9]{0,4})?", fullmatch=True),
    st.text(alphabet=AMOUNT_CHARS, min_size=0, max_size=12),
)
currencies = st.sampled_from(list(EXPONENT) + ["XXX", "usd", ""])
names = st.one_of(
    st.sampled_from(["alice", "bob", "carol", "", "a b"]),
    st.text(max_size=6),
)
weight_terms = st.builds(
    lambda name, w: name if w is None else f"{name}*{w}",
    names,
    st.one_of(st.none(), st.sampled_from(["0", "1", "2", "-1", "1e3", "", "x"]),
              st.integers(-5, 50).map(str)),
)

# Lines shaped like the real grammar, with random mutations of each slot.
grammar_lines = st.builds(
    lambda payer, verb, amt, cur, sep, terms: f"{payer} {verb} {amt} {cur}{sep}{','.join(terms)}",
    names,
    st.sampled_from(["paid", "paid", "owes", "PAID"]),
    amount_texts,
    currencies,
    st.sampled_from([" for ", " for ", " FOR ", "for", " for  "]),
    st.lists(weight_terms, min_size=0, max_size=4),
)
structured_lines = st.builds(
    lambda parts: "".join(parts),
    st.lists(st.sampled_from(TOKENS), max_size=25),
)
free_lines = st.text(max_size=80)
lines = st.one_of(grammar_lines, grammar_lines, structured_lines, free_lines)


def _amount_is_exact(amount_text: str, currency: str) -> bool:
    """True if amount_text has no non-zero digits beyond the currency's minor unit."""
    exp = EXPONENT[currency]
    # Use a context precision far above anything a fuzzed token can need, so the
    # check itself does not round away the digits it is trying to inspect.
    with localcontext() as ctx:
        ctx.prec = 10_000
        scaled = Decimal(amount_text).scaleb(exp)
        return scaled == scaled.to_integral_value()


@settings(
    max_examples=5000,
    deadline=None,
    suppress_health_check=[HealthCheck.too_slow],
)
@given(lines)
def test_parse_line_fuzz(line: str) -> None:
    try:
        expense = parse_line(line)
    except ValueError:
        return  # the documented rejection path
    # Any other exception propagates and fails the test (oracle part 1).

    # Oracle part 2: recover the amount token exactly as parse_line saw it.
    tokens = line.partition(" for ")[0].split()
    amount_text, currency = tokens[2], tokens[3]
    assert _amount_is_exact(amount_text, currency), (
        f"amount {amount_text!r} {currency} accepted but has digits beyond "
        f"{EXPONENT[currency]} decimal places: parsed to {expense.amount}"
    )
