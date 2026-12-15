"""Hypothesis-based fuzz harness for tabsplit.parse.parse_line.

Oracle, applied to every generated line. Three clauses, each with its own
property test so one failure class cannot mask another:

  1. no_unexpected_exception: parse_line either returns an Expense or raises
     ValueError. Any other exception type escaping is a violation.
  2. well_formed: on success the payer is non-empty, there is at least one
     weight, every weight name is non-empty, and every weight is a positive int.
  3. exact_amount: on success the amount text times 10**exponent is an integer
     equal to Money.minor. Digits beyond the currency's exponent must be
     rejected (parse_amount docstring), not silently truncated.
"""

from decimal import Decimal
from fractions import Fraction

import pytest
from hypothesis import HealthCheck, given, settings
from hypothesis import strategies as st

from tabsplit.money import EXPONENT
from tabsplit.parse import parse_line

FUZZ = settings(
    max_examples=2000,
    deadline=None,
    suppress_health_check=[HealthCheck.too_slow],
)


def _parse_or_none(line: str):
    """Return the Expense, None for a documented ValueError rejection.

    Any other exception propagates to the caller as a violation.
    """
    try:
        return parse_line(line)
    except ValueError:
        return None


def clause_no_unexpected_exception(line: str) -> None:
    try:
        parse_line(line)
    except ValueError:
        return
    except Exception as exc:
        raise AssertionError(
            f"non-ValueError escaped parse_line: {type(exc).__name__}: {exc}"
        ) from exc


def clause_well_formed(line: str) -> None:
    expense = _parse_or_none(line)
    if expense is None:
        return
    assert expense.payer != "", "empty payer accepted"
    assert expense.weights, "no weights accepted"
    for name, w in expense.weights.items():
        assert name != "", f"empty weight name accepted (weights={expense.weights!r})"
        assert type(w) is int and w >= 1, f"non-positive weight {w!r} for {name!r}"


def clause_exact_amount(line: str) -> None:
    try:
        expense = parse_line(line)
    except Exception:
        return  # rejections and crashes are judged by clause 1

    # Same tokenisation parse_line uses: head is everything before " for ".
    amount_text = line.partition(" for ")[0].split()[2]
    exp = EXPONENT[expense.amount.currency]
    exact = Fraction(Decimal(amount_text)) * 10**exp
    assert exact.denominator == 1 and exact.numerator == expense.amount.minor, (
        f"amount {amount_text!r} with {exp} decimal places parsed to "
        f"minor={expense.amount.minor}; exact value is {exact}"
    )


# --- raw, unstructured text -------------------------------------------------

@FUZZ
@given(st.text(max_size=120))
def test_raw_no_unexpected_exception(line):
    clause_no_unexpected_exception(line)


# --- structured lines that get past the head/tail split ---------------------

_word = st.text(alphabet=st.characters(blacklist_categories=("Cs",)), max_size=8)
_name = st.one_of(
    st.from_regex(r"[A-Za-z]{1,8}", fullmatch=True),
    _word,
    st.just(""),
)
_amount = st.one_of(
    st.from_regex(r"-?[0-9]{1,12}(\.[0-9]{0,6})?", fullmatch=True),
    st.from_regex(r"[0-9.eE+\-]{0,12}", fullmatch=True),
    st.sampled_from(["NaN", "sNaN", "Infinity", "-Infinity", "1e3", "0.1", "١٢.٥"]),
    _word,
)
_currency = st.one_of(
    st.sampled_from(list(EXPONENT)),
    st.sampled_from(["usd", "XXX", "", "JPY "]),
    _word,
)
_weight = st.one_of(
    st.just(""),
    st.integers(-5, 50).map(str),
    st.from_regex(r"[0-9_ +\-]{0,6}", fullmatch=True),
    _word,
)
_part = st.builds(
    lambda n, w: n + ("*" + w if w is not None else ""),
    _name,
    st.one_of(st.none(), _weight),
)


@st.composite
def expense_lines(draw):
    payer = draw(_name)
    verb = draw(st.sampled_from(["paid", "owes", ""]))
    amount = draw(_amount)
    currency = draw(_currency)
    parts = draw(st.lists(_part, max_size=5))
    sep = draw(st.sampled_from([" for ", " for", "for ", " FOR "]))
    ws = draw(st.sampled_from([" ", "  ", "\t"]))
    return ws.join([payer, verb, amount, currency]) + sep + ",".join(parts)


@FUZZ
@given(expense_lines())
def test_structured_no_unexpected_exception(line):
    clause_no_unexpected_exception(line)


@FUZZ
@given(expense_lines())
def test_structured_well_formed(line):
    clause_well_formed(line)


@FUZZ
@given(expense_lines())
def test_structured_exact_amount(line):
    clause_exact_amount(line)


# --- sanity: the oracle accepts known-good inputs ---------------------------

@pytest.mark.parametrize(
    "line",
    [
        "alice paid 12.50 USD for alice,bob,carol",
        "bob paid 3000 JPY for alice*2,bob",
    ],
)
def test_oracle_accepts_valid_examples(line):
    clause_no_unexpected_exception(line)
    clause_well_formed(line)
    clause_exact_amount(line)
