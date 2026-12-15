"""Property-based tests for tabsplit, derived from the specifications in the docstrings."""

from collections import defaultdict
from decimal import ROUND_HALF_EVEN, Decimal, localcontext

import pytest
from hypothesis import assume, given
from hypothesis import strategies as st

from tabsplit.allocate import allocate
from tabsplit.fx import convert
from tabsplit.money import EXPONENT, Money, parse_amount
from tabsplit.parse import Expense, parse_line
from tabsplit.settle import Transfer, settle

# The participant cap lives in tabsplit.api; it is 50.
MAX_PARTICIPANTS = 50

# ---------------------------------------------------------------------------
# Strategies
# ---------------------------------------------------------------------------

currencies = st.sampled_from(sorted(EXPONENT))
minor_units = st.integers(min_value=-(10**12), max_value=10**12)
money = st.builds(Money, minor=minor_units, currency=currencies)

names = st.text(alphabet="abcdefghijklmnopqrstuvwxyz", min_size=1, max_size=8)

rates = st.decimals(
    min_value=Decimal("0.0001"),
    max_value=Decimal("10000"),
    places=4,
    allow_nan=False,
    allow_infinity=False,
)


def amount_text(m: Money) -> str:
    """Decimal string for a Money, e.g. Money(1250, 'USD') -> '12.50'."""
    return str(m).split(" ")[0]


# ---------------------------------------------------------------------------
# money.py
# ---------------------------------------------------------------------------


@given(money)
def test_parse_amount_roundtrips_str(m):
    """Parsing the decimal rendering of a Money gives back the same Money."""
    assert parse_amount(amount_text(m), m.currency) == m


@given(
    currency=currencies,
    whole=st.integers(min_value=0, max_value=10**9),
    negative=st.booleans(),
    extra=st.integers(min_value=1, max_value=3),
    data=st.data(),
)
def test_parse_amount_rejects_too_many_decimals(currency, whole, negative, extra, data):
    """More fractional digits than the currency allows must be rejected."""
    exp = EXPONENT[currency]
    n_digits = exp + extra
    digits = data.draw(
        st.lists(st.sampled_from("0123456789"), min_size=n_digits - 1, max_size=n_digits - 1)
    )
    last = data.draw(st.sampled_from("123456789"))  # guarantees real excess precision
    text = f"{'-' if negative else ''}{whole}.{''.join(digits)}{last}"
    with pytest.raises(ValueError):
        parse_amount(text, currency)


@given(st.text(alphabet="ABCDEFGHIJKLMNOPQRSTUVWXYZ", min_size=3, max_size=3))
def test_parse_amount_rejects_unknown_currency(cur):
    assume(cur not in EXPONENT)
    with pytest.raises(ValueError):
        parse_amount("1", cur)


# ---------------------------------------------------------------------------
# fx.py
# ---------------------------------------------------------------------------


def reference_convert(m: Money, to: str, rate: Decimal) -> int:
    shift = EXPONENT[to] - EXPONENT[m.currency]
    with localcontext() as ctx:
        ctx.prec = 100
        exact = Decimal(m.minor) * rate * (Decimal(10) ** shift)
        return int(exact.quantize(Decimal(1), rounding=ROUND_HALF_EVEN))


@given(m=money, to=currencies, rate=rates)
def test_convert_uses_bankers_rounding(m, to, rate):
    assume(m.currency != to)
    result = convert(m, to, rate)
    assert isinstance(result, Money)
    assert result.currency == to
    assert result.minor == reference_convert(m, to, rate)


@given(m=money, rate=rates)
def test_convert_same_currency_returns_money_unchanged(m, rate):
    result = convert(m, m.currency, rate)
    assert isinstance(result, Money)
    assert result == m


# ---------------------------------------------------------------------------
# parse.py
# ---------------------------------------------------------------------------


@given(
    payer=names,
    m=money,
    participants=st.lists(
        st.tuples(names, st.integers(min_value=1, max_value=9), st.booleans()),
        min_size=1,
        max_size=10,
    ),
)
def test_parse_line_roundtrip(payer, m, participants):
    parts = []
    expected: dict[str, int] = defaultdict(int)
    for name, w, explicit in participants:
        parts.append(f"{name}*{w}" if (explicit or w != 1) else name)
        expected[name] += w
    line = f"{payer} paid {amount_text(m)} {m.currency} for {','.join(parts)}"

    exp = parse_line(line)
    assert isinstance(exp, Expense)
    assert exp.payer == payer
    assert exp.amount == m
    assert exp.weights == dict(expected)


@given(payer=names, verb=names, m=money, who=names)
def test_parse_line_rejects_wrong_verb(payer, verb, m, who):
    assume(verb != "paid")
    with pytest.raises(ValueError):
        parse_line(f"{payer} {verb} {amount_text(m)} {m.currency} for {who}")


# ---------------------------------------------------------------------------
# allocate.py
# ---------------------------------------------------------------------------

weight_lists = st.lists(
    st.integers(min_value=0, max_value=20), min_size=1, max_size=MAX_PARTICIPANTS
).filter(lambda ws: sum(ws) > 0)

totals = st.builds(
    Money, minor=st.integers(min_value=-(10**9), max_value=10**9), currency=currencies
)


@given(total=totals, weights=weight_lists)
def test_allocate_sum_is_exact(total, weights):
    """Rule 1 (and rule 3 for negative totals): shares sum exactly to the total."""
    shares = allocate(total, weights)
    assert len(shares) == len(weights)
    assert all(s.currency == total.currency for s in shares)
    assert sum(s.minor for s in shares) == total.minor


@given(total=totals, weights=weight_lists)
def test_allocate_equal_weights_differ_by_at_most_one(total, weights):
    """Rule 2 (and rule 3 for negative totals): equal weights -> shares within 1 unit."""
    shares = allocate(total, weights)
    by_weight: dict[int, list[int]] = defaultdict(list)
    for w, s in zip(weights, shares):
        by_weight[w].append(s.minor)
    for w, group in by_weight.items():
        assert max(group) - min(group) <= 1, (w, group)


@given(
    total=totals,
    n=st.integers(min_value=1, max_value=MAX_PARTICIPANTS),
    w=st.integers(min_value=1, max_value=20),
)
def test_allocate_uniform_weights(total, n, w):
    shares = [s.minor for s in allocate(total, [w] * n)]
    assert sum(shares) == total.minor
    assert max(shares) - min(shares) <= 1


@given(total=totals, weights=st.lists(st.integers(min_value=-5, max_value=5), max_size=10))
def test_allocate_rejects_invalid_weights(total, weights):
    assume(not weights or any(w < 0 for w in weights) or sum(weights) == 0)
    with pytest.raises(ValueError):
        allocate(total, weights)


@given(total=totals, extra=st.integers(min_value=1, max_value=20))
def test_allocate_rejects_too_many_participants(total, extra):
    with pytest.raises(ValueError):
        allocate(total, [1] * (MAX_PARTICIPANTS + extra))


# ---------------------------------------------------------------------------
# settle.py
# ---------------------------------------------------------------------------


@st.composite
def balanced(draw):
    people = draw(st.lists(names, min_size=1, max_size=12, unique=True))
    values = draw(
        st.lists(
            st.integers(min_value=-100, max_value=100),
            min_size=len(people) - 1,
            max_size=len(people) - 1,
        )
    )
    values.append(-sum(values))
    return dict(zip(people, values))


@given(balanced())
def test_settle_zeroes_all_balances(balances):
    transfers = settle(balances)
    remaining = dict(balances)
    for t in transfers:
        assert isinstance(t, Transfer)
        assert t.src in balances and t.dst in balances
        remaining[t.src] += t.minor  # debtor pays, so their negative balance rises
        remaining[t.dst] -= t.minor  # creditor receives, so their positive balance falls
    assert all(v == 0 for v in remaining.values()), remaining


@given(balanced())
def test_settle_transfers_are_positive(balances):
    for t in settle(balances):
        assert t.minor > 0, t


@given(balanced())
def test_settle_transfer_count_bound(balances):
    nonzero = sum(1 for v in balances.values() if v != 0)
    assert len(settle(balances)) <= max(nonzero - 1, 0)


@given(balanced(), st.integers(min_value=1, max_value=100), st.booleans())
def test_settle_rejects_unbalanced(balances, delta, sign):
    key = next(iter(balances))
    bad = dict(balances)
    bad[key] += delta if sign else -delta
    with pytest.raises(ValueError):
        settle(bad)
