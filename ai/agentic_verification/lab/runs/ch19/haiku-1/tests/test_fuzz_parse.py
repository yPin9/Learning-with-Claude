"""Hypothesis-based fuzz harness for tabsplit.parse.parse_line.

Oracle, applied to every generated input:
  1. Rejection must be a ValueError. Any other exception escaping parse_line
     is a violation.
  2. Acceptance must be exact: the parsed minor-unit integer must equal the
     decimal amount text scaled by the currency exponent (no silent rounding or
     truncation, as parse_amount's docstring requires), and every weight must be
     a positive int.

Failing inputs are collected across the whole Hypothesis run (not just the first
one, which is all a raising @given test reports), and the test fails listing
them all.
"""

from decimal import Decimal
from fractions import Fraction

import pytest
from hypothesis import HealthCheck, given, settings
from hypothesis import strategies as st

from tabsplit.money import EXPONENT
from tabsplit.parse import Expense, parse_line


def _check(line: str) -> str | None:
    """Return a violation description for `line`, or None if the oracle holds."""
    try:
        result = parse_line(line)
    except ValueError:
        return None
    except Exception as exc:  # noqa: BLE001 - any other exception is a finding
        return f"unexpected {type(exc).__name__}: {exc}"

    if not isinstance(result, Expense):
        return f"returned {type(result).__name__}, not Expense"

    # Accepted lines have exactly 4 head tokens, so these indexes are safe.
    amount_text = line.partition(" for ")[0].split()[2]
    exp = EXPONENT[result.amount.currency]
    try:
        exact = Fraction(Decimal(amount_text)) * 10**exp
    except Exception as exc:  # noqa: BLE001
        return f"accepted amount {amount_text!r} that Decimal rejects: {exc}"
    if Fraction(result.amount.minor) != exact:
        return (
            f"precision lost: amount {amount_text!r} {result.amount.currency} "
            f"-> minor={result.amount.minor}, exact minor={exact}"
        )

    for name, weight in result.weights.items():
        if type(weight) is not int or weight < 1:
            return f"non-positive weight for {name!r}: {weight!r}"
    return None


def _fuzz(strategy, max_examples: int = 2000) -> dict[str, str]:
    """Run Hypothesis over `strategy`; return {failing_input: violation}."""
    found: dict[str, str] = {}

    @settings(
        max_examples=max_examples,
        deadline=None,
        database=None,
        suppress_health_check=list(HealthCheck),
    )
    @given(strategy)
    def run(line: str) -> None:
        msg = _check(line)
        if msg is not None:
            found.setdefault(line, msg)

    run()
    return found


def _report(found: dict[str, str]) -> str:
    return "\n".join(f"{line!r}: {msg}" for line, msg in found.items())


# Structured lines: mostly well-formed, with random pieces swapped in.
_names = st.text(max_size=6)
_amounts = st.one_of(
    st.sampled_from(["NaN", "sNaN", "Infinity", "-Infinity", "-0"]),
    st.decimals(min_value=-(10**6), max_value=10**6, places=None).map(str),
    st.from_regex(r"-?[0-9]{1,6}(\.[0-9]{0,4})?", fullmatch=True),
    st.text(max_size=8),
)
_currencies = st.sampled_from(list(EXPONENT) + ["XXX", "usd", ""])
_verbs = st.sampled_from(["paid", "PAID", "owed", ""])
_weights = st.one_of(st.integers(-3, 5).map(str), st.just(""), st.text(max_size=3))
_parts = st.lists(
    st.builds(lambda n, w: n + ("*" + w if w is not None else ""),
              _names, st.none() | _weights),
    min_size=0,
    max_size=4,
)
structured_lines = st.builds(
    lambda p, v, a, c, parts: f"{p} {v} {a} {c} for {','.join(parts)}",
    _names, _verbs, _amounts, _currencies, _parts,
)

# Unstructured text, including separators and non-ASCII.
raw_lines = st.text(max_size=60)

# Hand-picked seeds drawn from reading parse.py and money.py.
SEEDS = [
    "alice paid 12.50 USD for alice,bob,carol",
    "bob paid 3000 JPY for alice*2,bob",
    "alice paid 1.555 USD for alice",
    "alice paid 12.5 JPY for alice",
    "alice paid Infinity USD for alice",
    "alice paid NaN USD for alice",
    "alice paid 1 USD for alice*-1",
    "alice paid 1 USD for alice*0",
    "alice paid 1 USD for alice*",
    "alice paid 1 USD for ",
    "alice paid 1 USD for ,",
    "alice paid ١٢ USD for alice",
]


@pytest.mark.parametrize("line", SEEDS)
def test_seed_inputs(line):
    msg = _check(line)
    assert msg is None, f"{line!r}: {msg}"


def test_fuzz_structured_lines():
    found = _fuzz(structured_lines)
    assert not found, "failing inputs:\n" + _report(found)


def test_fuzz_raw_text():
    found = _fuzz(raw_lines)
    assert not found, "failing inputs:\n" + _report(found)
