"""Property-based tests for tabsplit, checking the specs stated in the module docstrings."""

from decimal import ROUND_HALF_EVEN, Decimal

import pytest
from hypothesis import assume, example, given, settings
from hypothesis import strategies as st

from tabsplit.allocate import allocate
from tabsplit.api import MAX_PARTICIPANTS
from tabsplit.fx import convert
from tabsplit.money import EXPONENT, Money, parse_amount
from tabsplit.parse import Expense, parse_line
from tabsplit.settle import Transfer, settle

CURRENCIES = sorted(EXPONENT)

currencies = st.sampled_from(CURRENCIES)
minors = st.integers(min_value=-(10**12), max_value=10**12)


@st.composite
def moneys(draw, currency=None):
    cur = currency if currency is not None else draw(currencies)
    return Money(draw(minors), cur)


def body_of(m: Money) -> str:
    """The numeric part of str(Money), e.g. '-12.50'."""
    return str(m).rsplit(" ", 1)[0]


# ---------------------------------------------------------------------------
# money.py
# ---------------------------------------------------------------------------


@given(moneys())
def test_parse_amount_roundtrips_canonical_text(m):
    assert parse_amount(body_of(m), m.currency) == m


@given(
    currency=currencies,
    whole=st.integers(min_value=0, max_value=10**9),
    negative=st.booleans(),
    data=st.data(),
)
@example(currency="USD", whole=12, negative=False, data=None)
@example(currency="JPY", whole=12, negative=False, data=None)
def test_parse_amount_rejects_too_many_decimal_places(currency, whole, negative, data):
    exp = EXPONENT[currency]
    n_digits = exp + 1
    if data is None:
        digits = "0" * (n_digits - 1) + "5"
    else:
        extra = data.draw(st.integers(min_value=0, max_value=3))
        prefix = data.draw(
            st.text(alphabet="0123456789", min_size=n_digits - 1 + extra, max_size=n_digits - 1 + extra)
        )
        last = data.draw(st.sampled_from("123456789"))
        digits = prefix + last  # last digit nonzero => genuinely too precise
    text = f"{'-' if negative else ''}{whole}.{digits}"
    with pytest.raises(ValueError):
        parse_amount(text, currency)


@given(currencies, st.integers(min_value=0, max_value=10**9))
def test_parse_amount_accepts_integers(currency, whole):
    m = parse_amount(str(whole), currency)
    assert m == Money(whole * 10 ** EXPONENT[currency], currency)


@given(st.text(min_size=1).filter(lambda s: s not in EXPONENT))
def test_unknown_currency_rejected(cur):
    with pytest.raises(ValueError):
        parse_amount("1", cur)


# ---------------------------------------------------------------------------
# fx.py
# ---------------------------------------------------------------------------

rates = st.decimals(
    min_value=Decimal("0.000001"),
    max_value=Decimal("100000"),
    places=6,
    allow_nan=False,
    allow_infinity=False,
)


def expected_convert(m: Money, to: str, rate: Decimal) -> Money:
    shift = EXPONENT[to] - EXPONENT[m.currency]
    value = Decimal(m.minor) * rate * (Decimal(10) ** shift)
    return Money(int(value.quantize(Decimal(1), rounding=ROUND_HALF_EVEN)), to)


@given(moneys(), currencies, rates)
# exact ties: must round to even
@example(Money(1, "USD"), "EUR", Decimal("2.5"))  # 2.5 -> 2
@example(Money(1, "USD"), "EUR", Decimal("3.5"))  # 3.5 -> 4
@example(Money(-1, "USD"), "EUR", Decimal("2.5"))  # -2.5 -> -2
@example(Money(150, "USD"), "JPY", Decimal("1"))  # 1.5 -> 2
@example(Money(250, "USD"), "JPY", Decimal("1"))  # 2.5 -> 2
@example(Money(1, "EUR"), "USD", Decimal("0.29"))  # float(0.29)*1 rounding trap
@example(Money(10**12, "USD"), "KWD", Decimal("1.1"))  # precision beyond float
def test_convert_uses_bankers_rounding(m, to, rate):
    result = convert(m, to, rate)
    assert isinstance(result, Money)
    assert result.currency == to
    assert result == expected_convert(m, to, rate)


@given(moneys(), rates)
def test_convert_same_currency_returns_money(m, rate):
    result = convert(m, m.currency, rate)
    assert isinstance(result, Money)
    assert result == m


# ---------------------------------------------------------------------------
# parse.py
# ---------------------------------------------------------------------------

names = st.text(alphabet="abcdefghijklmnopqrstuvwxyz", min_size=1, max_size=8)


@given(
    payer=names,
    amount=moneys(),
    entries=st.lists(
        st.tuples(names, st.integers(min_value=1, max_value=20), st.booleans()),
        min_size=1,
        max_size=10,
    ),
)
def test_parse_line_roundtrip(payer, amount, entries):
    parts = []
    expected: dict[str, int] = {}
    for name, w, explicit in entries:
        parts.append(f"{name}*{w}" if (explicit or w != 1) else name)
        expected[name] = expected.get(name, 0) + w
    line = f"{payer} paid {body_of(amount)} {amount.currency} for {','.join(parts)}"
    exp = parse_line(line)
    assert exp == Expense(payer, amount, expected)


@given(payer=names, verb=names.filter(lambda v: v != "paid"), amount=moneys(), who=names)
def test_parse_line_rejects_wrong_verb(payer, verb, amount, who):
    line = f"{payer} {verb} {body_of(amount)} {amount.currency} for {who}"
    with pytest.raises(ValueError):
        parse_line(line)


# ---------------------------------------------------------------------------
# allocate.py
# ---------------------------------------------------------------------------

weight_lists = st.lists(
    st.integers(min_value=0, max_value=100), min_size=1, max_size=MAX_PARTICIPANTS
).filter(lambda ws: sum(ws) > 0)


@given(moneys(), weight_lists)
def test_allocate_sum_is_exact(total, weights):
    shares = allocate(total, weights)
    assert len(shares) == len(weights)
    assert all(s.currency == total.currency for s in shares)
    assert sum(s.minor for s in shares) == total.minor


@given(moneys(), weight_lists)
@example(Money(5, "USD"), [1, 1, 1, 1])  # remainder must not all go to one person
@example(Money(-5, "USD"), [1, 1, 1, 1])
@example(Money(99, "JPY"), [1] * 50)
def test_allocate_equal_weights_differ_by_at_most_one(total, weights):
    shares = allocate(total, weights)
    by_weight: dict[int, list[int]] = {}
    for w, s in zip(weights, shares):
        by_weight.setdefault(w, []).append(s.minor)
    for w, group in by_weight.items():
        assert max(group) - min(group) <= 1, (w, group)


@given(moneys(), st.integers(min_value=1, max_value=100), st.integers(min_value=1, max_value=MAX_PARTICIPANTS))
def test_allocate_uniform_weights(total, w, n):
    shares = [s.minor for s in allocate(total, [w] * n)]
    assert sum(shares) == total.minor
    assert max(shares) - min(shares) <= 1


@given(moneys(), weight_lists)
def test_allocate_negation_symmetric_on_totals(total, weights):
    # Rule 3: refunds obey rules 1 and 2 as well.
    neg = Money(-total.minor, total.currency)
    shares = allocate(neg, weights)
    assert sum(s.minor for s in shares) == neg.minor
    by_weight: dict[int, list[int]] = {}
    for w, s in zip(weights, shares):
        by_weight.setdefault(w, []).append(s.minor)
    for group in by_weight.values():
        assert max(group) - min(group) <= 1


@given(moneys())
def test_allocate_rejects_bad_weights(total):
    for bad in ([], [0], [0, 0], [1, -1], [-1]):
        with pytest.raises(ValueError):
            allocate(total, bad)
    with pytest.raises(ValueError):
        allocate(total, [1] * (MAX_PARTICIPANTS + 1))


# ---------------------------------------------------------------------------
# settle.py
# ---------------------------------------------------------------------------


@st.composite
def balance_maps(draw):
    values = draw(st.lists(st.integers(min_value=-(10**9), max_value=10**9), min_size=0, max_size=30))
    values.append(-sum(values))
    return {f"p{i}": v for i, v in enumerate(values)}


def check_settlement(balances: dict[str, int], transfers: list[Transfer]) -> None:
    remaining = dict(balances)
    for t in transfers:
        assert isinstance(t.minor, int)
        assert t.minor > 0, t
        assert t.src in balances and t.dst in balances
        assert t.src != t.dst
        remaining[t.src] += t.minor
        remaining[t.dst] -= t.minor
    assert all(v == 0 for v in remaining.values()), remaining
    nonzero = sum(1 for v in balances.values() if v != 0)
    assert len(transfers) <= max(nonzero - 1, 0)


@given(balance_maps())
@example({"a": 10, "b": -10, "c": 5, "d": -5})  # simultaneous exhaustion
@example({"a": 3, "b": 3, "c": -3, "d": -3})
@example({"a": 0, "b": 0})
@example({})
def test_settle_spec(balances):
    check_settlement(balances, settle(balances))


@given(balance_maps(), st.integers(min_value=1, max_value=10**6))
def test_settle_rejects_nonzero_sum(balances, delta):
    broken = dict(balances)
    broken["p0"] += delta
    with pytest.raises(ValueError):
        settle(broken)
