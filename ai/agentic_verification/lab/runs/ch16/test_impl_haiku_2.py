"""Hypothesis property tests for the specifications stated in the tabsplit docstrings.

Each property corresponds to a documented specification. A failing property means
the current implementation does not satisfy that specification.
"""

import string
from decimal import ROUND_HALF_EVEN, Decimal

import pytest
from hypothesis import assume, given, strategies as st

from tabsplit.allocate import allocate
from tabsplit.fx import convert
from tabsplit.money import EXPONENT, Money, parse_amount
from tabsplit.parse import parse_line
from tabsplit.settle import settle

CURRENCIES = sorted(EXPONENT)
currencies = st.sampled_from(CURRENCIES)
moneys = st.builds(Money, st.integers(min_value=-10**12, max_value=10**12), currencies)

# Exact decimal rates from 0.0001 to 10000.
rates = st.integers(min_value=1, max_value=10**8).map(lambda n: Decimal(n).scaleb(-4))

person_names = st.text(alphabet=string.ascii_lowercase, min_size=1, max_size=4)


# ---------------------------------------------------------------------------
# money.py
# ---------------------------------------------------------------------------

@given(moneys)
def test_money_str_round_trips_through_parse_amount(m):
    # str() yields "<amount> <CUR>"; parse_amount takes only the amount part.
    text = str(m).split()[0]
    assert parse_amount(text, m.currency).minor == m.minor


@st.composite
def over_precision_amount(draw):
    """Amounts whose fractional part has more digits than the currency allows.

    The final fractional digit is non-zero, so the excess precision is real.
    """
    cur = draw(currencies)
    exp = EXPONENT[cur]
    whole = draw(st.integers(min_value=0, max_value=10**6))
    head = draw(st.text(alphabet="0123456789", min_size=exp, max_size=exp))
    tail = draw(st.sampled_from("123456789"))
    frac = head + tail  # length exp + 1
    return cur, f"{whole}.{frac}"


@given(over_precision_amount())
def test_parse_amount_rejects_excess_decimal_places(case):
    cur, text = case
    with pytest.raises(ValueError):
        parse_amount(text, cur)


# ---------------------------------------------------------------------------
# fx.py
# ---------------------------------------------------------------------------

@given(moneys, currencies, rates)
def test_convert_rounds_half_even_to_target_minor_unit(m, to, rate):
    assume(m.currency != to)
    shift = EXPONENT[to] - EXPONENT[m.currency]
    exact = Decimal(m.minor) * rate * (Decimal(10) ** shift)
    expected = int(exact.to_integral_value(rounding=ROUND_HALF_EVEN))
    result = convert(m, to, rate)
    assert result.currency == to
    assert result.minor == expected


@given(moneys)
def test_convert_same_currency_is_identity(m):
    # Per the signature, the return value is a Money; with rate 1 it must equal the input.
    result = convert(m, m.currency, Decimal(1))
    assert isinstance(result, Money)
    assert result.minor == m.minor


# ---------------------------------------------------------------------------
# parse.py
# ---------------------------------------------------------------------------

@st.composite
def expense_lines(draw):
    payer = draw(person_names)
    entries = draw(
        st.lists(
            st.tuples(person_names, st.none() | st.integers(min_value=1, max_value=9)),
            min_size=1,
            max_size=8,
        )
    )
    tail = ",".join(n if w is None else f"{n}*{w}" for n, w in entries)
    expected: dict[str, int] = {}
    for n, w in entries:
        expected[n] = expected.get(n, 0) + (1 if w is None else w)
    line = f"{payer} paid 1.00 USD for {tail}"
    return line, payer, expected


@given(expense_lines())
def test_parse_line_weights_and_payer(case):
    line, payer, expected = case
    expense = parse_line(line)
    assert expense.payer == payer
    assert expense.weights == expected


# ---------------------------------------------------------------------------
# allocate.py
# ---------------------------------------------------------------------------

totals = st.integers(min_value=-10**9, max_value=10**9)
weight_lists = (
    st.lists(st.integers(min_value=0, max_value=20), min_size=1, max_size=10)
    .filter(lambda ws: sum(ws) > 0)
)


@given(totals, weight_lists)
def test_allocate_shares_sum_exactly_to_total(t, weights):
    shares = allocate(Money(t, "USD"), weights)
    assert len(shares) == len(weights)
    assert all(s.currency == "USD" for s in shares)
    assert sum(s.minor for s in shares) == t


@given(totals, weight_lists)
def test_allocate_equal_weights_differ_by_at_most_one_unit(t, weights):
    shares = [s.minor for s in allocate(Money(t, "USD"), weights)]
    for w in set(weights):
        group = [s for s, ww in zip(shares, weights) if ww == w]
        assert max(group) - min(group) <= 1


# ---------------------------------------------------------------------------
# settle.py
# ---------------------------------------------------------------------------

@st.composite
def zero_sum_balances(draw):
    keys = draw(st.lists(person_names, unique=True, max_size=8))
    if not keys:
        return {}
    vals = draw(
        st.lists(
            st.integers(min_value=-10**6, max_value=10**6),
            min_size=len(keys),
            max_size=len(keys),
        )
    )
    vals[-1] = -sum(vals[:-1])  # force the balances to sum to zero
    return dict(zip(keys, vals))


@given(zero_sum_balances())
def test_settle_zeroes_every_balance(balances):
    net = dict(balances)
    for t in settle(balances):
        net[t.src] += t.minor  # the debtor pays, so their balance rises toward zero
        net[t.dst] -= t.minor  # the creditor is paid, so their balance falls toward zero
    assert all(v == 0 for v in net.values())


@given(zero_sum_balances())
def test_settle_every_transfer_is_positive(balances):
    assert all(t.minor > 0 for t in settle(balances))


@given(zero_sum_balances())
def test_settle_transfer_count_bound(balances):
    nonzero = sum(1 for v in balances.values() if v != 0)
    # The literal bound "nonzero - 1" is -1 when nobody has a nonzero balance,
    # which no transfer list can satisfy. The intended bound there is 0.
    assert len(settle(balances)) <= max(nonzero - 1, 0)
